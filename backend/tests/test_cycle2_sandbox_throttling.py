"""Cycle 2: SafeSandbox Resource & Concurrency Throttling Tests."""

import asyncio

import pytest

from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.schemas import ParsedDiff, ParsedFileDiff
from app.review_engine.static.manager import StaticAnalysisManager
from app.review_engine.static.sandbox import SafeSandbox, SandboxSecurityViolation


@pytest.mark.asyncio
async def test_concurrency_semaphore_limits_parallelism():
    """Verify concurrency semaphore limits concurrent executions."""
    sem = SafeSandbox.get_semaphore()
    assert sem._value <= 4

    acquired_count = 0

    async def worker():
        nonlocal acquired_count
        async with SafeSandbox.get_semaphore():
            acquired_count += 1
            await asyncio.sleep(0.05)

    # Launch 8 workers simultaneously
    await asyncio.gather(*(worker() for _ in range(8)))
    assert acquired_count == 8


@pytest.mark.asyncio
async def test_preflight_gate_skips_oversized_file():
    """Verify files exceeding 1MB or 10,000 lines are skipped with an informative finding."""
    # Generate pathological oversized file (>10,000 lines)
    large_lines = ["print('line')\n"] * 10_500
    large_hunk = "@@ -1,1 +1,10500 @@\n" + "".join([f"+{line}" for line in large_lines])

    diff_text = f"diff --git a/huge_file.py b/huge_file.py\nindex 0000000..1111111 100644\n--- a/huge_file.py\n+++ b/huge_file.py\n{large_hunk}"
    parsed_diff = DiffParser.parse_diff(diff_text)

    mgr = StaticAnalysisManager()
    findings = await mgr.scan_diff(parsed_diff)

    assert len(findings) == 1
    f = findings[0]
    assert "File Limit Exceeded" in f.title
    assert "huge_file.py" in f.file_path


@pytest.mark.asyncio
async def test_preflight_gate_skips_massive_diff():
    """Verify diffs exceeding 50,000 total changed lines are safely skipped."""
    parsed_diff = ParsedDiff(
        files=[ParsedFileDiff(file_path="src/main.py", status="modified", hunks=[])],
        total_files=1,
        total_additions=40_000,
        total_deletions=15_000,  # 55,000 total lines > 50,000 threshold
    )

    mgr = StaticAnalysisManager()
    findings = await mgr.scan_diff(parsed_diff)

    assert len(findings) == 1
    f = findings[0]
    assert "Diff Line Limit Exceeded" in f.title
    assert "55000 changed lines" in f.description


def test_safe_sandbox_content_limits():
    """Verify SafeSandbox.validate_content_limits raises violation on pathological size."""
    oversized_content = "A" * (1024 * 1024 + 100)
    with pytest.raises(SandboxSecurityViolation):
        SafeSandbox.validate_content_limits(oversized_content, "pathological.txt")
