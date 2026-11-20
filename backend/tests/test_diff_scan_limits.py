"""Issue #106: bounded diff analysis, tenant-scoped persistence, and scanner resource limits."""

import asyncio
import json
import sys
from typing import List

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.schemas import EngineFinding
from app.review_engine.static.base import BaseStaticScanner, ScannerTool, ScanTarget
from app.review_engine.static.manager import StaticAnalysisManager
from app.review_engine.static.sandbox import SafeSandbox

ENDPOINTS = ["/api/v1/reviews/analyze-diff", "/api/v1/reviews/scan-static"]
ENVELOPE = 64 * 1024


def make_diff(n_files: int = 1, added_lines: int = 1) -> str:
    parts = []
    for i in range(n_files):
        parts.append(f"diff --git a/f{i}.py b/f{i}.py\n--- a/f{i}.py\n+++ b/f{i}.py\n@@ -0,0 +1,{added_lines} @@")
        parts.extend(f"+x{i}_{j} = {j}" for j in range(added_lines))
    return "\n".join(parts)


def body(diff: str) -> dict:
    return {"diff_text": diff, "commit_sha": "test-sha", "provider": "mock"}


async def review_count(db_session) -> int:
    return (await db_session.execute(select(func.count(Review.id)))).scalar_one()


@pytest.fixture
async def tenants(db_session):
    """Own org (matches auth_headers) and a foreign org, each with a repository and PR."""
    db_session.add_all([
        Organization(id="test-org-id", name="Own", slug="own-106"),
        Organization(id="org-other-106", name="Other", slug="other-106"),
    ])
    for repo_id, org_id, gh_id in [("repo-own", "test-org-id", 10601), ("repo-other", "org-other-106", 10602)]:
        db_session.add(Repository(
            id=repo_id, organization_id=org_id, github_repo_id=gh_id,
            name=repo_id, full_name=f"acme/{repo_id}", owner_login="acme", is_active=True,
        ))
    await db_session.flush()
    for pr_id, repo_id in [("pr-own", "repo-own"), ("pr-other", "repo-other")]:
        db_session.add(PullRequest(
            id=pr_id, repository_id=repo_id, pr_number=1, title="t", author_login="dev",
            source_branch="feat", target_branch="main", head_sha="h", base_sha="b",
        ))
    await db_session.commit()


# --- 413: body limit before JSON parsing ---

@pytest.mark.parametrize("url", ENDPOINTS)
async def test_oversized_body_rejected_by_content_length(client, auth_headers, monkeypatch, url):
    monkeypatch.setattr(settings, "MAX_DIFF_BYTES", 1000)
    resp = await client.post(url, json=body("+" * (ENVELOPE + 2000)), headers=auth_headers)
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


@pytest.mark.parametrize("url", ENDPOINTS)
async def test_oversized_chunked_body_rejected(client, auth_headers, monkeypatch, url):
    monkeypatch.setattr(settings, "MAX_DIFF_BYTES", 1000)
    payload = json.dumps(body("+" * (ENVELOPE + 2000))).encode()

    async def chunks():
        for i in range(0, len(payload), 8192):
            yield payload[i:i + 8192]

    headers = {**auth_headers, "Content-Type": "application/json"}
    resp = await client.post(url, content=chunks(), headers=headers)
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


async def test_body_exactly_at_limit_is_not_413(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "MAX_DIFF_BYTES", 1000)
    raw = json.dumps(body(make_diff())).encode()
    raw += b" " * (1000 + ENVELOPE - len(raw))  # trailing JSON whitespace pads to the exact limit
    headers = {**auth_headers, "Content-Type": "application/json"}
    resp = await client.post(ENDPOINTS[0], content=raw, headers=headers)
    assert resp.status_code == 200


# --- 422: line and file count limits ---

async def test_diff_line_limit(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "MAX_DIFF_LINES", 20)
    at_limit = make_diff(added_lines=16)  # 4 header lines + 16
    assert at_limit.count("\n") + 1 == 20
    assert (await client.post(ENDPOINTS[0], json=body(at_limit), headers=auth_headers)).status_code == 200

    resp = await client.post(ENDPOINTS[0], json=body(make_diff(added_lines=17)), headers=auth_headers)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_diff_file_limit(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "MAX_DIFF_FILES", 3)
    assert (await client.post(ENDPOINTS[0], json=body(make_diff(n_files=3)), headers=auth_headers)).status_code == 200

    resp = await client.post(ENDPOINTS[0], json=body(make_diff(n_files=4)), headers=auth_headers)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


# --- Authorization and tenant-scoped persistence ---

@pytest.mark.parametrize("url", ENDPOINTS)
async def test_foreign_repository_forbidden(client, auth_headers, db_session, tenants, url):
    payload = {**body(make_diff()), "repository_id": "repo-other", "pull_request_id": "pr-other"}
    resp = await client.post(url, json=payload, headers=auth_headers)
    assert resp.status_code == 403
    assert await review_count(db_session) == 0


async def test_missing_repository_not_found(client, auth_headers, tenants):
    payload = {**body(make_diff()), "repository_id": "repo-missing"}
    assert (await client.post(ENDPOINTS[0], json=payload, headers=auth_headers)).status_code == 404


async def test_pr_from_other_repository_not_found(client, auth_headers, db_session, tenants):
    payload = {**body(make_diff()), "repository_id": "repo-own", "pull_request_id": "pr-other"}
    resp = await client.post(ENDPOINTS[0], json=payload, headers=auth_headers)
    assert resp.status_code == 404
    assert await review_count(db_session) == 0


async def test_pr_without_repository_rejected(client, auth_headers, tenants):
    payload = {**body(make_diff()), "pull_request_id": "pr-own"}
    assert (await client.post(ENDPOINTS[0], json=payload, headers=auth_headers)).status_code == 422


async def test_own_repository_and_pr_persists_review(client, auth_headers, db_session, tenants):
    payload = {**body(make_diff()), "repository_id": "repo-own", "pull_request_id": "pr-own"}
    resp = await client.post(ENDPOINTS[0], json=payload, headers=auth_headers)
    assert resp.status_code == 200
    assert await review_count(db_session) == 1


@pytest.mark.parametrize("url", ENDPOINTS)
async def test_valid_diff_without_scope_still_works(client, auth_headers, url):
    assert (await client.post(url, json=body(make_diff()), headers=auth_headers)).status_code == 200


# --- Scanner process limits ---

SLEEP_ARGS = [sys.executable, "-c", "import time; time.sleep(30)"]


async def test_scanner_timeout_kills_process():
    code, out, err = await SafeSandbox.execute_scanner_command(SLEEP_ARGS, timeout=0.5)
    assert code == -1
    assert "timed out" in err


async def test_cancelled_scan_kills_process(monkeypatch):
    spawned = []
    original = asyncio.create_subprocess_exec

    async def capture(*args, **kwargs):
        proc = await original(*args, **kwargs)
        spawned.append(proc)
        return proc

    monkeypatch.setattr(asyncio, "create_subprocess_exec", capture)
    task = asyncio.create_task(SafeSandbox.execute_scanner_command(SLEEP_ARGS, timeout=30))
    for _ in range(100):
        if spawned:
            break
        await asyncio.sleep(0.05)
    assert spawned, "scanner process never started"

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await asyncio.wait_for(spawned[0].wait(), timeout=5)
    assert spawned[0].returncode is not None


class TrackingScanner(BaseStaticScanner):
    tool = ScannerTool.RUFF
    name = "tracking"
    supported_extensions = {".py"}

    def __init__(self):
        self.active = 0
        self.peak = 0
        self.done = 0

    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        self.active += 1
        self.peak = max(self.peak, self.active)
        await asyncio.sleep(0.05)
        self.active -= 1
        self.done += 1
        return []


async def test_manager_respects_concurrency_limit(monkeypatch):
    monkeypatch.setattr(settings, "SCANNER_CONCURRENCY_LIMIT", 2)
    monkeypatch.setattr(SafeSandbox, "_concurrency_semaphore", None)
    scanner = TrackingScanner()
    await StaticAnalysisManager(scanners=[scanner]).scan_diff(DiffParser.parse_diff(make_diff(n_files=6)))
    assert scanner.done == 6
    assert scanner.peak == 2


async def test_manager_caps_scanned_files(monkeypatch):
    monkeypatch.setattr(settings, "MAX_DIFF_FILES", 2)
    mgr = StaticAnalysisManager(scanners=[TrackingScanner()])
    targets = mgr._build_targets_from_diff(DiffParser.parse_diff(make_diff(n_files=3)))
    assert [t.file_path for t in targets] == ["f0.py", "f1.py"]
    assert [f.title for f in mgr._skipped_file_findings] == ["Static Analysis Skipped: File Count Limit Exceeded"]
