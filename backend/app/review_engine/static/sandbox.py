"""Sandboxed Execution Environment & Security Guardrails.

Enforces zero arbitrary code execution, environment secret scrubbing,
strict timeouts, and isolated temporary workspaces.
"""

import asyncio
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.logging import logger

# Resource Limits
MAX_FILE_SIZE_BYTES = 1024 * 1024  # 1 MB
MAX_OUTPUT_BYTES = 2 * 1024 * 1024  # 2 MB
DEFAULT_TIMEOUT_SECONDS = 10.0
MAX_SOURCE_LINES = 10_000

# Environment variables that must NEVER be leaked to scanners
SENSITIVE_ENV_PATTERNS = [
    "KEY",
    "SECRET",
    "TOKEN",
    "AUTH",
    "PASS",
    "CRED",
    "DATABASE",
    "URL",
    "API",
    "PRIVATE",
    "REVORA",
    "GEMINI",
    "OPENAI",
    "OLLAMA",
    "GITHUB",
    "AWS",
]

# Safe variables allowed in scanner processes
SAFE_ENV_ALLOWLIST = {
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "TEMP",
    "TMP",
    "LOCALAPPDATA",
    "APPDATA",
    "HOME",
    "USERPROFILE",
    "LANG",
    "LC_ALL",
    "NODE_PATH",
    "PYTHONPATH",
    "PYTHONHOME",
}


class SandboxSecurityViolation(Exception):
    """Raised when PR code or payload violates sandbox constraints."""
    pass


class SafeSandbox:
    """Manages restricted execution, environment isolation, and resource bounds."""

    _concurrency_semaphore: Optional[asyncio.Semaphore] = None

    @classmethod
    def get_semaphore(cls) -> asyncio.Semaphore:
        """Get or initialize the concurrency semaphore limiting simultaneous scanner execution."""
        if cls._concurrency_semaphore is None:
            limit = getattr(settings, "SCANNER_CONCURRENCY_LIMIT", 4)
            cls._concurrency_semaphore = asyncio.Semaphore(limit)
        return cls._concurrency_semaphore

    @classmethod
    def get_sanitized_environment(cls) -> Dict[str, str]:
        """Produce a clean, unprivileged environment stripped of all application secrets."""
        sanitized: Dict[str, str] = {}
        for k, v in os.environ.items():
            k_upper = k.upper()
            if k_upper in SAFE_ENV_ALLOWLIST:
                sanitized[k] = v
                continue

            # Strip any sensitive patterns
            if any(p in k_upper for p in SENSITIVE_ENV_PATTERNS):
                continue

            # Allow other standard system vars
            if not k.startswith("_"):
                sanitized[k] = v

        return sanitized

    @classmethod
    def validate_content_limits(cls, content: str, file_path: str = "") -> None:
        """Enforce resource bounds on input source code to prevent algorithmic DoS."""
        if len(content.encode("utf-8", errors="ignore")) > MAX_FILE_SIZE_BYTES:
            raise SandboxSecurityViolation(
                f"File {file_path} exceeds maximum static scan size limit of {MAX_FILE_SIZE_BYTES} bytes."
            )

        line_count = content.count("\n") + 1
        if line_count > MAX_SOURCE_LINES:
            raise SandboxSecurityViolation(
                f"File {file_path} exceeds maximum line limit ({line_count} > {MAX_SOURCE_LINES})."
            )

    @classmethod
    @asynccontextmanager
    async def isolated_workspace(cls) -> AsyncGenerator[str, None]:
        """Create an ephemeral, restricted scratch directory that is automatically purged."""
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
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        input_data: Optional[str] = None,
    ) -> Tuple[int, str, str]:
        """Execute a trusted static analysis binary with strict resource and isolation constraints.
        
        Guarantees:
        1. shell=False (Never invokes system command shell).
        2. Sanitized environment (Zero secrets leaked).
        3. Hard timeout cancellation (Never hangs indefinitely).
        4. Truncated output (Never overwhelms system memory).
        5. Concurrency throttled via asyncio.Semaphore (Issue #52).
        """
        async with cls.get_semaphore():
            env = cls.get_sanitized_environment()

            try:
                process = await asyncio.create_subprocess_exec(
                    *args,
                    cwd=cwd,
                    env=env,
                    stdin=asyncio.subprocess.PIPE if input_data is not None else None,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )

                stdin_bytes = input_data.encode("utf-8") if input_data is not None else None

                try:
                    stdout_data, stderr_data = await asyncio.wait_for(
                        process.communicate(input=stdin_bytes),
                        timeout=timeout,
                    )
                except asyncio.TimeoutError:
                    try:
                        process.kill()
                        await process.wait()
                    except Exception:
                        pass
                    logger.warning(f"Scanner process {args[0]} timed out after {timeout}s and was terminated.")
                    return -1, "", f"Scan timed out after {timeout} seconds."

                stdout_str = stdout_data[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
                stderr_str = stderr_data[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")

                return process.returncode if process.returncode is not None else 0, stdout_str, stderr_str

            except FileNotFoundError:
                return 127, "", f"Scanner binary '{args[0]}' not found on host."
            except Exception as exc:
                logger.error(f"Error executing scanner command {args}: {exc}")
                return -1, "", str(exc)

