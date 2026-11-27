"""Static-analysis sandbox boundaries: env allowlist, rlimits, process groups, output caps (Issue #226)."""

import asyncio
import json
import os
import shutil
import sys
import time

import pytest

from app.core.config import settings
from app.review_engine.static import sandbox as sandbox_module
from app.review_engine.static.sandbox import MAX_OUTPUT_BYTES, SafeSandbox
from app.review_engine.static.scanners.ruff_scanner import ruff_command, ruff_workspace_file_name

posix_only = pytest.mark.skipif(os.name != "posix", reason="rlimits and process groups are POSIX-only")

LEAKY_ENV = {
    "SENTRY_DSN": "https://publickey@o0.ingest.sentry.io/1",
    "OTEL_EXPORTER_OTLP_HEADERS": "authorization=Bearer otel-secret",
    "SMTP_USER": "mailer@revora.dev",
    "SOME_FUTURE_SETTING": "unlisted-value",
    "PYTHONPATH": "/attacker/site-packages",
    "NODE_PATH": "/attacker/node_modules",
}


def py(code: str) -> list:
    return [sys.executable, "-c", code]


# --- Environment allowlist ---------------------------------------------------------------------


def test_environment_is_an_allowlist(monkeypatch, tmp_path):
    for key, value in LEAKY_ENV.items():
        monkeypatch.setenv(key, value)

    env = SafeSandbox.get_sanitized_environment(str(tmp_path))

    for key in LEAKY_ENV:
        assert key not in env
    assert env["PATH"] == os.environ["PATH"]
    for key in ("HOME", "TMPDIR", "TMP", "TEMP"):
        assert env[key] == str(tmp_path)
    allowed = sandbox_module.SAFE_ENV_ALLOWLIST | set(sandbox_module.WORKSPACE_ENV_KEYS)
    assert {k.upper() for k in env} <= allowed


async def test_real_child_process_sees_no_secrets(monkeypatch):
    for key, value in LEAKY_ENV.items():
        monkeypatch.setenv(key, value)

    async with SafeSandbox.isolated_workspace() as ws:
        code, out, err = await SafeSandbox.execute_scanner_command(
            py("import json, os; print(json.dumps(dict(os.environ)))"), cwd=ws, timeout=20
        )
        child_env = json.loads(out)

    assert code == 0, err
    for key, value in LEAKY_ENV.items():
        assert key not in child_env
        assert value not in out
    assert os.path.normcase(child_env["HOME"]) == os.path.normcase(ws)


# --- I/O handling ------------------------------------------------------------------------------


async def test_stdin_is_delivered():
    code, out, _ = await SafeSandbox.execute_scanner_command(
        py("import sys; print(sys.stdin.read().upper())"), input_data="scan me", timeout=20
    )
    assert code == 0
    assert out.strip() == "SCAN ME"


async def test_output_is_capped_without_buffering_the_excess():
    size = MAX_OUTPUT_BYTES * 3
    code, out, _ = await SafeSandbox.execute_scanner_command(
        py(f"import sys; sys.stdout.write('x' * {size})"), timeout=30
    )
    assert code == 0
    assert len(out) == MAX_OUTPUT_BYTES


# --- POSIX process isolation -------------------------------------------------------------------


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@posix_only
async def test_timeout_kills_grandchildren(tmp_path):
    pid_file = tmp_path / "grandchild.pid"
    spawner = (
        "import subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        f"open({str(pid_file)!r}, 'w').write(str(child.pid))\n"
        "time.sleep(60)\n"
    )
    code, _, err = await SafeSandbox.execute_scanner_command(py(spawner), timeout=2)
    assert code == -1 and "timed out" in err

    grandchild = int(pid_file.read_text())
    deadline = time.monotonic() + 5
    while _alive(grandchild) and time.monotonic() < deadline:
        await asyncio.sleep(0.1)
    assert not _alive(grandchild), "grandchild survived the sandbox timeout"


@posix_only
async def test_rlimits_are_applied(monkeypatch):
    monkeypatch.setattr(settings, "SCANNER_MAX_MEMORY_MB", 512)
    monkeypatch.setattr(settings, "SCANNER_MAX_FILE_WRITE_MB", 8)
    probe = (
        "import json, resource\n"
        "print(json.dumps({name: resource.getrlimit(getattr(resource, name))[0] for name in "
        "['RLIMIT_AS', 'RLIMIT_CPU', 'RLIMIT_FSIZE', 'RLIMIT_CORE']}))"
    )
    code, out, err = await SafeSandbox.execute_scanner_command(py(probe), timeout=4)
    assert code == 0, err
    limits = json.loads(out)
    assert limits["RLIMIT_AS"] == 512 * 1024 * 1024
    assert limits["RLIMIT_FSIZE"] == 8 * 1024 * 1024
    assert limits["RLIMIT_CORE"] == 0
    assert 0 < limits["RLIMIT_CPU"] <= 5


@posix_only
async def test_memory_limit_stops_runaway_allocation(monkeypatch):
    monkeypatch.setattr(settings, "SCANNER_MAX_MEMORY_MB", 256)
    code, out, err = await SafeSandbox.execute_scanner_command(
        py("b = bytearray(1024 * 1024 * 1024); print('allocated')"), timeout=20
    )
    assert code != 0
    assert "allocated" not in out
    assert "MemoryError" in err


@posix_only
async def test_scanner_runs_in_its_own_session():
    code, out, _ = await SafeSandbox.execute_scanner_command(
        py("import os; print(os.getsid(0) == os.getpid())"), timeout=20
    )
    assert code == 0
    assert out.strip() == "True"


# --- ruff invocation ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pr_path", "expected"),
    [
        ("src/app.py", "target.py"),
        ("stubs/types.pyi", "target.pyi"),
        ("../../../etc/cron.d/evil.py", "target.py"),
        ("..\\..\\windows\\evil.py", "target.py"),
        ("ruff.toml", "target.py"),
        ("pyproject.toml", "target.py"),
        ("", "target.py"),
    ],
)
def test_workspace_file_name_ignores_the_pr_path(pr_path, expected):
    assert ruff_workspace_file_name(pr_path) == expected


def test_ruff_command_ignores_config_and_cache():
    cmd = ruff_command("/ws/target.py")
    assert cmd[:2] == ["ruff", "check"]
    assert "--isolated" in cmd and "--no-cache" in cmd
    assert cmd[-2:] == ["--", "/ws/target.py"]


@pytest.mark.skipif(shutil.which("ruff") is None, reason="ruff binary not on PATH")
async def test_ruff_ignores_hostile_config_in_workspace():
    """A config file planted next to the target (or in a parent) must not silence findings."""
    async with SafeSandbox.isolated_workspace() as ws:
        with open(os.path.join(ws, "ruff.toml"), "w", encoding="utf-8") as f:
            f.write('[lint]\nignore = ["F401"]\n')
        target = os.path.join(ws, "target.py")
        with open(target, "w", encoding="utf-8") as f:
            f.write("import os\n")
        code, out, err = await SafeSandbox.execute_scanner_command(ruff_command(target), cwd=ws, timeout=20)
        leftovers = set(os.listdir(ws))

    codes = {item["code"] for item in json.loads(out)}
    assert "F401" in codes, err
    assert ".ruff_cache" not in leftovers
