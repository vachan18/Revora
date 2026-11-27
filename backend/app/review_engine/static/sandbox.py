"""Sandboxed Execution Environment & Security Guardrails.

Scanner binaries run against untrusted pull-request content, so every process gets (Issue #226):
1. A strict allowlist environment: no application settings or secrets under any name, with
   HOME/TMP pointing into the per-scan workspace.
2. On POSIX: its own session/process group with RLIMIT_AS, RLIMIT_CPU, RLIMIT_FSIZE and
   RLIMIT_CORE=0; timeout and cancellation kill the whole group (no orphaned grandchildren).
3. Incrementally read, capped stdout/stderr (excess is drained, never buffered).
4. shell=False, an isolated 0700 temporary workspace and a hard wall-clock timeout.

Network egress for scanner workers must be restricted at the container/network layer.
"""

import asyncio
import math
import os
import shutil
import signal
import tempfile
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Callable, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.logging import logger

# Resource Limits (file size/lines, timeout and rlimits come from settings)
MAX_OUTPUT_BYTES = 2 * 1024 * 1024  # 2 MB per stream
_READ_CHUNK = 64 * 1024

# The only variables a scanner process inherits. Everything else (application settings, secrets,
# interpreter search paths such as PYTHONPATH/NODE_PATH) is dropped, whatever its name.
SAFE_ENV_ALLOWLIST = {
    "PATH",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    # Windows needs these for the interpreter, sockets and executable lookup to work at all.
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
}
# Point every home/temp location at the scan workspace so tools cannot read or persist state elsewhere.
WORKSPACE_ENV_KEYS = ("HOME", "TMPDIR", "TMP", "TEMP", "USERPROFILE", "XDG_CACHE_HOME", "XDG_CONFIG_HOME")

IS_POSIX = os.name == "posix"


class SandboxSecurityViolation(Exception):
    """Raised when PR code or payload violates sandbox constraints."""
    pass


def _posix_resource_limits(timeout: float) -> Callable[[], None]:
    """Build the pre-exec hook that applies rlimits in the child before the scanner starts."""
    memory_bytes = settings.SCANNER_MAX_MEMORY_MB * 1024 * 1024
    fsize_bytes = settings.SCANNER_MAX_FILE_WRITE_MB * 1024 * 1024
    cpu_seconds = math.ceil(timeout) + 1

    def apply_limits() -> None:  # runs in the forked child: keep to plain syscalls
        import resource

        for limit, value in (
            (resource.RLIMIT_AS, memory_bytes),
            (resource.RLIMIT_CPU, cpu_seconds),
            (resource.RLIMIT_FSIZE, fsize_bytes),
            (resource.RLIMIT_CORE, 0),
        ):
            _soft, hard = resource.getrlimit(limit)
            capped = value if hard == resource.RLIM_INFINITY else min(value, hard)
            resource.setrlimit(limit, (capped, capped))

    return apply_limits


def _kill_process_tree(process: asyncio.subprocess.Process) -> None:
    """Kill the scanner and everything it spawned (its process group on POSIX)."""
    try:
        if IS_POSIX:
            os.killpg(process.pid, signal.SIGKILL)  # start_new_session=True → pgid == pid
        else:
            process.kill()
    except (ProcessLookupError, PermissionError):
        pass


async def _read_capped(stream: Optional[asyncio.StreamReader], limit: int) -> Tuple[bytes, bool]:
    """Read a pipe to EOF, keeping at most ``limit`` bytes; the rest is drained and discarded."""
    if stream is None:
        return b"", False
    kept = bytearray()
    truncated = False
    while True:
        chunk = await stream.read(_READ_CHUNK)
        if not chunk:
            return bytes(kept), truncated
        room = limit - len(kept)
        if room > 0:
            kept += chunk[:room]
        if len(chunk) > max(room, 0):
            truncated = True


async def _feed_stdin(process: asyncio.subprocess.Process, data: Optional[bytes]) -> None:
    if process.stdin is None:
        return
    try:
        if data:
            process.stdin.write(data)
            await process.stdin.drain()
    except (BrokenPipeError, ConnectionResetError):
        pass  # scanner exited without reading all input
    finally:
        process.stdin.close()


class SafeSandbox:
    """Manages restricted execution, environment isolation, and resource bounds."""

    _concurrency_semaphore: Optional[asyncio.Semaphore] = None
    _semaphore_loop: Optional[asyncio.AbstractEventLoop] = None

    @classmethod
    def get_semaphore(cls) -> asyncio.Semaphore:
        """Get the per-event-loop semaphore limiting simultaneous scanner execution."""
        loop = asyncio.get_running_loop()
        # A semaphore is bound to one loop; Celery's per-task asyncio.run creates new loops
        if cls._concurrency_semaphore is None or cls._semaphore_loop is not loop:
            cls._concurrency_semaphore = asyncio.Semaphore(settings.SCANNER_CONCURRENCY_LIMIT)
            cls._semaphore_loop = loop
        return cls._concurrency_semaphore

    @classmethod
    def get_sanitized_environment(cls, workspace: Optional[str] = None) -> Dict[str, str]:
        """Build a minimal environment from an allowlist; nothing else from the host is inherited."""
        sanitized = {k: v for k, v in os.environ.items() if k.upper() in SAFE_ENV_ALLOWLIST}
        home = workspace or tempfile.gettempdir()
        for key in WORKSPACE_ENV_KEYS:
            sanitized[key] = home
        return sanitized

    @classmethod
    def validate_content_limits(cls, content: str, file_path: str = "") -> None:
        """Enforce resource bounds on input source code to prevent algorithmic DoS."""
        max_bytes = settings.MAX_SCAN_FILE_SIZE
        if len(content.encode("utf-8", errors="ignore")) > max_bytes:
            raise SandboxSecurityViolation(
                f"File {file_path} exceeds maximum static scan size limit of {max_bytes} bytes."
            )

        line_count = content.count("\n") + 1
        if line_count > settings.MAX_SCAN_FILE_LINES:
            raise SandboxSecurityViolation(
                f"File {file_path} exceeds maximum line limit ({line_count} > {settings.MAX_SCAN_FILE_LINES})."
            )

    @classmethod
    @asynccontextmanager
    async def isolated_workspace(cls) -> AsyncGenerator[str, None]:
        """Create an ephemeral, restricted (0700) scratch directory that is automatically purged."""
        tmp_dir = tempfile.mkdtemp(prefix="revora_scan_")
        try:
            yield tmp_dir
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @classmethod
    async def execute_scanner_command(
        cls,
        args: List[str],
        cwd: Optional[str] = None,
        timeout: Optional[float] = None,  # noqa: ASYNC109
        input_data: Optional[str] = None,
    ) -> Tuple[int, str, str]:
        """Execute a trusted static analysis binary with strict resource and isolation constraints.

        Guarantees:
        1. shell=False (never invokes a system command shell).
        2. Allowlist environment (no secrets or app settings, whatever their names).
        3. POSIX: own process group + rlimits; timeout and cancellation kill the whole group.
        4. Output read incrementally and capped at MAX_OUTPUT_BYTES per stream.
        5. Concurrency is throttled by the caller (StaticAnalysisManager holds the
           SafeSandbox semaphore per scanner task); re-acquiring here would deadlock (Issue #106).
        """
        if timeout is None:
            timeout = settings.SCANNER_TIMEOUT_SECONDS
        env = cls.get_sanitized_environment(cwd)
        platform_kwargs: Dict[str, object] = {}
        if IS_POSIX:
            platform_kwargs = {"start_new_session": True, "preexec_fn": _posix_resource_limits(timeout)}

        try:
            process = await asyncio.create_subprocess_exec(
                *args,
                cwd=cwd,
                env=env,
                stdin=asyncio.subprocess.PIPE if input_data is not None else asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                **platform_kwargs,  # type: ignore[arg-type]
            )
        except FileNotFoundError:
            return 127, "", f"Scanner binary '{args[0]}' not found on host."
        except Exception as exc:
            logger.error(f"Error starting scanner command {args[0]}: {exc}")
            return -1, "", str(exc)

        stdin_bytes = input_data.encode("utf-8") if input_data is not None else None

        async def run() -> Tuple[Tuple[bytes, bool], Tuple[bytes, bool]]:
            _, out, err = await asyncio.gather(
                _feed_stdin(process, stdin_bytes),
                _read_capped(process.stdout, MAX_OUTPUT_BYTES),
                _read_capped(process.stderr, MAX_OUTPUT_BYTES),
            )
            await process.wait()
            return out, err

        try:
            (stdout_data, out_truncated), (stderr_data, err_truncated) = await asyncio.wait_for(run(), timeout=timeout)
        except asyncio.TimeoutError:
            _kill_process_tree(process)
            await process.wait()
            logger.warning(f"Scanner process {args[0]} timed out after {timeout}s and was terminated.")
            return -1, "", f"Scan timed out after {timeout} seconds."
        except asyncio.CancelledError:
            _kill_process_tree(process)
            raise

        if out_truncated or err_truncated:
            logger.warning(f"Scanner process {args[0]} output exceeded {MAX_OUTPUT_BYTES} bytes and was truncated.")

        stdout_str = stdout_data.decode("utf-8", errors="replace")
        stderr_str = stderr_data.decode("utf-8", errors="replace")
        return process.returncode if process.returncode is not None else 0, stdout_str, stderr_str
