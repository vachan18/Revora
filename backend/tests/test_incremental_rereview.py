"""Incremental re-review and stable finding identity (Issue #115).

Covers fixed, recurring, relocated (moved lines, renamed file, reworded AI title), new,
suppressed, and reopened findings; incremental vs. full scope (first review, force-push,
compare failure); comment dedupe (one push never duplicates comments, legacy markers);
GitHub thread resolution; retry idempotency via the reconciliation snapshot; superseded
jobs; check-run conclusion over carried findings; the resolved-findings API; and migration 0009.
"""

import uuid
from typing import Dict, List
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.finding_identity import FindingIdentity
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.review_job import ReviewJob
from app.review_engine.finding_identity import (
    assign_fingerprints,
    compute_fingerprint,
    match_identities,
    normalize_title,
)
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.schemas import EngineFinding, ReviewEngineResult
from app.review_engine.validator import FindingValidator
from app.services import review_job_runner as runner
from app.services.finding_service import FindingService
from app.services.github_review_publisher import GitHubReviewPublisher
from app.services.review_service import ReviewService

BASE = "app.integrations.github.github_service."


# --------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------


def file_diff(path: str, lines: List[str]) -> str:
    body = "".join(f"+{line}\n" for line in lines)
    return f"diff --git a/{path} b/{path}\n--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n{body}"


def finding(path: str, line: int, title: str, *, severity: str = "medium", category: str = "security", rule_id=None):
    return EngineFinding(
        category=category,
        severity=severity,
        file_path=path,
        line_start=line,
        line_end=line,
        title=title,
        description=f"{title} description",
        technical_evidence="evidence",
        potential_impact="impact",
        suggested_remediation="fix it",
        confidence_score=0.9,
        source="ai-review-engine",
        rule_id=rule_id,
    )


A_LINES = ["import os", "def run(cmd):", "    os.system(cmd)", "    return True"]
B_LINES = ["def q(user):", "    return db.execute('SELECT * FROM t WHERE id=' + user)"]


class GitHub:
    """Patches every GitHub call the publisher makes."""

    def __init__(self):
        self.create_check_run = AsyncMock(return_value={"id": 9001})
        self.update_check_run = AsyncMock(return_value={})
        self.create_commit_status = AsyncMock(return_value={})
        self.get_diff = AsyncMock(return_value="")
        self.get_comments = AsyncMock(return_value=[])
        self.get_reviews = AsyncMock(return_value=[])
        self.create_review = AsyncMock(side_effect=self._create_review)
        self.compare = AsyncMock(return_value={"status": "ahead", "files": []})
        self.list_review_comments = AsyncMock(side_effect=self._list_review_comments)
        self.reply = AsyncMock(return_value={"id": 1})
        self.find_thread = AsyncMock(return_value="THREAD_NODE")
        self.resolve_thread = AsyncMock(return_value=True)
        self._next_review_id = 7000
        self._next_comment_id = 100
        self._posted: Dict[int, List[dict]] = {}
        self._patches = [
            patch(BASE + "create_check_run", self.create_check_run),
            patch(BASE + "update_check_run", self.update_check_run),
            patch(BASE + "create_commit_status", self.create_commit_status),
            patch(BASE + "get_pull_request_diff", self.get_diff),
            patch(BASE + "get_pull_request_comments", self.get_comments),
            patch(BASE + "get_pull_request_reviews", self.get_reviews),
            patch(BASE + "create_pull_request_review", self.create_review),
            patch(BASE + "compare_commits", self.compare),
            patch(BASE + "list_review_comments", self.list_review_comments),
            patch(BASE + "reply_to_review_comment", self.reply),
            patch(BASE + "find_review_thread_id", self.find_thread),
            patch(BASE + "resolve_review_thread", self.resolve_thread),
        ]

    async def _create_review(self, **kwargs):
        self._next_review_id += 1
        comments = []
        for c in kwargs.get("comments") or []:
            self._next_comment_id += 1
            comments.append({"id": self._next_comment_id, "body": c["body"], "path": c["path"]})
        self._posted[self._next_review_id] = comments
        return {"id": self._next_review_id}

    async def _list_review_comments(self, **kwargs):
        return self._posted.get(kwargs["review_id"], [])

    @property
    def posted_comment_bodies(self) -> List[str]:
        return [c["body"] for comments in self._posted.values() for c in comments]

    def last_review_kwargs(self) -> dict:
        return self.create_review.call_args.kwargs

    def __enter__(self):
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self._patches:
            p.stop()


async def make_pr(db_session, *, org_id=None):
    uid = uuid.uuid4().hex[:10]
    org = Organization(name="Acme", slug=f"acme-{uid}", **({"id": org_id} if org_id else {}))
    db_session.add(org)
    await db_session.flush()
    install = GitHubInstallation(
        installation_id=int(uid, 16) % 10**9, organization_id=org.id, account_login="acme", is_active=True
    )
    db_session.add(install)
    await db_session.flush()
    repo = Repository(
        organization_id=org.id,
        name="web",
        full_name=f"acme/web-{uid}",
        owner_login="acme",
        default_branch="main",
        github_repo_id=int(uid, 16) % 10**9,
        installation_id=install.id,
    )
    db_session.add(repo)
    await db_session.flush()
    pr = PullRequest(
        repository_id=repo.id,
        pr_number=11,
        title="t",
        author_login="dev",
        source_branch="f",
        target_branch="main",
        head_sha="sha-0",
        base_sha="base",
    )
    db_session.add(pr)
    await db_session.commit()
    return pr, repo


def make_publisher(db_session, findings: List[EngineFinding]) -> GitHubReviewPublisher:
    """Publisher whose pipeline returns ``findings`` (restricted to analysed files) and persists them for real."""
    pub = GitHubReviewPublisher(db_session)

    async def run(diff_text, commit_sha, review_id, repository_id, pull_request_id, db, **_kw):
        parsed = DiffParser.parse_diff(diff_text)
        analysed = {f.file_path for f in parsed.files}
        fs = [f.model_copy(deep=True) for f in findings if f.file_path in analysed]
        assign_fingerprints(fs, parsed)
        summary = FindingValidator.calculate_summary(findings=fs, duration_ms=1, provider_used="mock", model_used="m")
        await pub.pipeline._persist_results(
            db=db,
            review_id=review_id,
            repository_id=repository_id,
            pull_request_id=pull_request_id,
            commit_sha=commit_sha,
            findings=fs,
            summary=summary,
            duration_ms=1,
        )
        return ReviewEngineResult(review_id=review_id, commit_sha=commit_sha, findings=fs, summary=summary)

    pub.pipeline.run = AsyncMock(side_effect=run)
    return pub


async def push(db_session, gh: GitHub, pr, sha: str, diff: str, findings, *, compare_files=None, compare_status="ahead"):
    """Simulate a push: move the PR head, create the review + job, and execute it."""
    pr = await db_session.get(PullRequest, pr.id, populate_existing=True)
    pr.head_sha = sha
    await db_session.commit()
    review, job, _ = await ReviewService(db_session).ensure_review_and_job(
        pull_request_id=pr.id, repository_id=pr.repository_id, commit_sha=sha, rerun_completed=False
    )
    gh.get_diff.return_value = diff
    gh.compare.return_value = {"status": compare_status, "files": compare_files or []}
    pub = make_publisher(db_session, findings)
    result = await pub.execute_review_job(job.id)
    return result, pub


async def identities(db_session, pr_id) -> List[FindingIdentity]:
    return list(
        (
            await db_session.execute(
                select(FindingIdentity)
                .where(FindingIdentity.pull_request_id == pr_id)
                .order_by(FindingIdentity.file_path)
                .execution_options(populate_existing=True)
            )
        ).scalars()
    )


def changed(*paths: str, status: str = "modified") -> List[dict]:
    return [{"filename": p, "previous_filename": None, "status": status} for p in paths]


# --------------------------------------------------------------------------------------------
# Fingerprint / matching units
# --------------------------------------------------------------------------------------------


def test_fingerprint_is_independent_of_line_numbers():
    a = finding("a.py", 3, "Command injection via os.system")
    b = finding("a.py", 40, "Command injection via os.system")
    assert compute_fingerprint(a, "os.system(cmd)") == compute_fingerprint(b, "os.system(cmd)")


def test_fingerprint_differs_by_path_category_and_anchor():
    base = finding("a.py", 3, "Command injection")
    assert compute_fingerprint(base, "x") != compute_fingerprint(finding("b.py", 3, "Command injection"), "x")
    assert compute_fingerprint(base, "x") != compute_fingerprint(
        finding("a.py", 3, "Command injection", category="performance"), "x"
    )
    assert compute_fingerprint(base, "x") != compute_fingerprint(base, "y")


def test_normalize_title_drops_identifiers_literals_and_numbers():
    assert normalize_title("SQL injection in `get_user` at line 42 via 'id'") == "sql injection in at line via"


def test_assign_fingerprints_disambiguates_collisions():
    parsed = DiffParser.parse_diff(file_diff("a.py", A_LINES))
    f1 = finding("a.py", 99, "Same title")  # outside the diff: empty anchor
    f2 = finding("a.py", 98, "Same title")
    assign_fingerprints([f1, f2], parsed)
    assert f1.fingerprint and f2.fingerprint and f1.fingerprint != f2.fingerprint


def test_match_is_one_to_one_and_prefers_closest_fuzzy_candidate():
    class Ident:
        def __init__(self, id_, line):
            self.id, self.fingerprint, self.anchor_hash = id_, f"fp-{id_}", None
            self.file_path, self.category, self.title, self.line_start = "a.py", "security", "Unsafe eval of input", line

    near, far = Ident("near", 10), Ident("far", 25)
    f1 = finding("a.py", 12, "Unsafe eval of user input")
    f2 = finding("a.py", 13, "Unsafe eval of user input")
    f1.fingerprint, f2.fingerprint = "x1", "x2"
    matches, unmatched = match_identities([f1, f2], [near, far])
    assert {matches[id(f1)].id, matches[id(f2)].id} == {"near", "far"}
    assert matches[id(f1)].id == "near"  # closest wins
    assert unmatched == []


def test_filter_diff_to_files_keeps_only_requested_sections():
    diff = file_diff("a.py", A_LINES) + file_diff("b.py", B_LINES)
    out = DiffParser.filter_diff_to_files(diff, {"b.py"})
    assert "b/b.py" in out and "b/a.py" not in out
    assert DiffParser.filter_diff_to_files(diff, set()) == ""


# --------------------------------------------------------------------------------------------
# Lifecycle: new -> recurring/relocated -> fixed -> reopened, carried and suppressed
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_first_review_is_full_and_comments_each_new_finding_once(db_session):
    pr, _ = await make_pr(db_session)
    fa, fb = finding("a.py", 3, "Command injection"), finding("b.py", 2, "SQL injection")
    with GitHub() as gh:
        result, _ = await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES) + file_diff("b.py", B_LINES), [fa, fb])

    assert result["status"] == "completed"
    assert result["review_scope"] == "full"
    assert result["new_findings_count"] == 2 and result["inline_published"] == 2
    gh.compare.assert_not_called()  # nothing to compare against on the first review
    idents = await identities(db_session, pr.id)
    assert [i.status for i in idents] == ["open", "open"]
    assert all(i.github_comment_id for i in idents)  # comment ids captured for later resolution
    review = (await db_session.execute(select(Review).where(Review.commit_sha == "sha-1"))).scalar_one()
    assert review.review_scope == "full" and review.new_findings_count == 2 and review.reconciled_at is not None
    rows = (await db_session.execute(select(ReviewFinding).where(ReviewFinding.review_id == review.id))).scalars().all()
    assert {r.occurrence_state for r in rows} == {"new"} and all(r.identity_id for r in rows)


@pytest.mark.asyncio
async def test_recurring_relocated_finding_keeps_identity_and_is_not_recommented(db_session):
    pr, _ = await make_pr(db_session)
    a1 = finding("a.py", 3, "Command injection")
    b1 = finding("b.py", 2, "SQL injection")
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES) + file_diff("b.py", B_LINES), [a1, b1])
        before = {i.file_path: (i.id, i.github_comment_id) for i in await identities(db_session, pr.id)}

        # Push 2 inserts three lines above the vulnerable call in a.py; b.py is untouched.
        shifted = ["# a", "# b", "# c"] + A_LINES
        a2 = finding("a.py", 6, "Command injection")
        result, pub = await push(
            db_session, gh, pr, "sha-2",
            file_diff("a.py", shifted) + file_diff("b.py", B_LINES), [a2, b1],
            compare_files=changed("a.py"),
        )

    assert result["review_scope"] == "incremental"
    assert result["new_findings_count"] == 0 and result["inline_published"] == 0
    assert result["recurring_findings_count"] == 2  # a.py recurring + b.py carried
    assert gh.create_review.call_count == 2 and gh.last_review_kwargs()["comments"] == []
    # Only the changed file was re-analysed.
    analysed_diff = pub.pipeline.run.call_args.kwargs["diff_text"]
    assert "b/a.py" in analysed_diff and "b/b.py" not in analysed_diff

    after = {i.file_path: i for i in await identities(db_session, pr.id)}
    assert after["a.py"].id == before["a.py"][0] and after["a.py"].line_start == 6
    assert after["a.py"].github_comment_id == before["a.py"][1]
    assert after["b.py"].status == "open"
    review2 = (await db_session.execute(select(Review).where(Review.commit_sha == "sha-2"))).scalar_one()
    states = {
        r.file_path: r.occurrence_state
        for r in (await db_session.execute(select(ReviewFinding).where(ReviewFinding.review_id == review2.id))).scalars()
    }
    assert states == {"a.py": "recurring", "b.py": "carried"}
    assert review2.total_findings == 2  # carried finding still counted at this commit


@pytest.mark.asyncio
async def test_reworded_ai_title_on_same_code_is_the_same_finding(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
        result, _ = await push(
            db_session, gh, pr, "sha-2", file_diff("a.py", A_LINES),
            [finding("a.py", 3, "Shell command built from untrusted input")],
            compare_files=changed("a.py"),
        )
    assert result["new_findings_count"] == 0 and result["inline_published"] == 0
    assert len(await identities(db_session, pr.id)) == 1


@pytest.mark.asyncio
async def test_finding_in_renamed_file_is_relocated_not_new(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
        original = (await identities(db_session, pr.id))[0]
        result, _ = await push(
            db_session, gh, pr, "sha-2", file_diff("cmd/run.py", A_LINES),
            [finding("cmd/run.py", 3, "Command injection")],
            compare_files=[{"filename": "cmd/run.py", "previous_filename": "a.py", "status": "renamed"}],
        )
    idents = await identities(db_session, pr.id)
    assert len(idents) == 1 and idents[0].id == original.id
    assert idents[0].file_path == "cmd/run.py" and idents[0].status == "open"
    assert result["new_findings_count"] == 0 and result["resolved_findings_count"] == 0


@pytest.mark.asyncio
async def test_fixed_finding_resolves_and_its_thread_is_resolved_once(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(
            db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES) + file_diff("b.py", B_LINES),
            [finding("a.py", 3, "Command injection"), finding("b.py", 2, "SQL injection")],
        )
        fixed = ["import subprocess", "def run(cmd):", "    subprocess.run([cmd], check=True)", "    return True"]
        result, _ = await push(
            db_session, gh, pr, "sha-2", file_diff("a.py", fixed) + file_diff("b.py", B_LINES), [],
            compare_files=changed("a.py"),
        )

    assert result["resolved_findings_count"] == 1
    idents = {i.file_path: i for i in await identities(db_session, pr.id)}
    assert idents["a.py"].status == "resolved" and idents["a.py"].resolved_commit_sha == "sha-2"
    assert idents["a.py"].github_resolution_state == "resolved"
    assert idents["a.py"].github_thread_node_id == "THREAD_NODE"
    assert idents["b.py"].status == "open"  # untouched file: carried, not wrongly resolved
    gh.reply.assert_awaited_once()
    assert gh.reply.call_args.kwargs["comment_id"] == idents["a.py"].github_comment_id
    gh.resolve_thread.assert_awaited_once()
    assert gh.resolve_thread.call_args.kwargs["thread_id"] == "THREAD_NODE"
    old_rows = (
        await db_session.execute(select(ReviewFinding).where(ReviewFinding.identity_id == idents["a.py"].id))
    ).scalars().all()
    assert old_rows and all(r.is_resolved and r.finding_status == "resolved" for r in old_rows)
    summary = gh.last_review_kwargs()["body"]
    assert "✅ Resolved (1)" in summary and "Incremental review of 1 file(s)" in summary


@pytest.mark.asyncio
async def test_reopened_finding_gets_a_fresh_comment(db_session):
    pr, _ = await make_pr(db_session)
    fixed = ["import subprocess", "def run(cmd):", "    subprocess.run([cmd], check=True)", "    return True"]
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
        await push(db_session, gh, pr, "sha-2", file_diff("a.py", fixed), [], compare_files=changed("a.py"))
        resolved = (await identities(db_session, pr.id))[0]
        result, _ = await push(
            db_session, gh, pr, "sha-3", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")],
            compare_files=changed("a.py"),
        )

    ident = (await identities(db_session, pr.id))[0]
    assert ident.id == resolved.id
    assert ident.status == "open" and ident.reopened_count == 1 and ident.resolved_at is None
    assert result["reopened_findings_count"] == 1 and result["inline_published"] == 1
    assert ident.github_comment_id is not None and ident.github_resolution_state == "none"


@pytest.mark.asyncio
async def test_dismissed_finding_stays_suppressed_across_pushes(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("b.py", B_LINES), [finding("b.py", 2, "SQL injection", severity="high")])
        row = (await db_session.execute(select(ReviewFinding))).scalars().one()
        await FindingService(db_session).dismiss_finding(row.id, "Parameterized upstream; false positive")
        assert (await identities(db_session, pr.id))[0].status == "suppressed"

        result, _ = await push(
            db_session, gh, pr, "sha-2", file_diff("b.py", B_LINES + ["# touched"]),
            [finding("b.py", 2, "SQL injection", severity="high")],
            compare_files=changed("b.py"),
        )

    assert result["suppressed_findings_count"] == 1 and result["inline_published"] == 0
    review2 = (await db_session.execute(select(Review).where(Review.commit_sha == "sha-2"))).scalar_one()
    new_row = (await db_session.execute(select(ReviewFinding).where(ReviewFinding.review_id == review2.id))).scalars().one()
    assert new_row.finding_status == "dismissed_false_positive" and new_row.occurrence_state == "suppressed"
    assert new_row.dismissal_reason == "Parameterized upstream; false positive"
    # A suppressed high finding does not block the check.
    assert gh.update_check_run.call_args.kwargs["conclusion"] == "success"


@pytest.mark.asyncio
async def test_confirming_a_dismissed_finding_reopens_its_identity(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("b.py", B_LINES), [finding("b.py", 2, "SQL injection")])
    row = (await db_session.execute(select(ReviewFinding))).scalars().one()
    svc = FindingService(db_session)
    await svc.dismiss_finding(row.id, "not reachable")
    await svc.confirm_finding(row.id)
    assert (await identities(db_session, pr.id))[0].status == "open"


@pytest.mark.asyncio
async def test_check_run_blocks_on_carried_high_finding_in_unanalysed_file(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(
            db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES) + file_diff("b.py", B_LINES),
            [finding("b.py", 2, "SQL injection", severity="high")],
        )
        await push(
            db_session, gh, pr, "sha-2", file_diff("a.py", A_LINES + ["# more"]) + file_diff("b.py", B_LINES), [],
            compare_files=changed("a.py"),
        )
    assert gh.update_check_run.call_args.kwargs["conclusion"] == "failure"


# --------------------------------------------------------------------------------------------
# Scope fallbacks
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("compare_status", ["diverged", "behind"])
async def test_rewritten_history_falls_back_to_full_review(db_session, compare_status):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(
            db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES) + file_diff("b.py", B_LINES),
            [finding("a.py", 3, "Command injection"), finding("b.py", 2, "SQL injection")],
        )
        result, pub = await push(
            db_session, gh, pr, "sha-2", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")],
            compare_files=changed("a.py"), compare_status=compare_status,
        )
    assert result["review_scope"] == "full"
    assert pub.pipeline.run.call_args.kwargs["diff_text"] == file_diff("a.py", A_LINES)
    idents = {i.file_path: i.status for i in await identities(db_session, pr.id)}
    assert idents == {"a.py": "open", "b.py": "resolved"}  # full scope: b.py gone from the PR


@pytest.mark.asyncio
async def test_compare_failure_falls_back_to_full_review(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
        gh.compare.side_effect = RuntimeError("boom")
        result, _ = await push(db_session, gh, pr, "sha-2", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
    assert result["review_scope"] == "full" and result["new_findings_count"] == 0


@pytest.mark.asyncio
async def test_incremental_review_with_nothing_to_analyse_resolves_reverted_file(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(
            db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES) + file_diff("b.py", B_LINES),
            [finding("a.py", 3, "Command injection"), finding("b.py", 2, "SQL injection")],
        )
        # a.py was reverted to the base branch: it changed since sha-1 but is no longer in the PR diff.
        result, pub = await push(
            db_session, gh, pr, "sha-2", file_diff("b.py", B_LINES), [finding("b.py", 2, "SQL injection")],
            compare_files=changed("a.py"),
        )
    pub.pipeline.run.assert_not_called()
    idents = {i.file_path: i.status for i in await identities(db_session, pr.id)}
    assert idents == {"a.py": "resolved", "b.py": "open"}
    assert result["resolved_findings_count"] == 1


# --------------------------------------------------------------------------------------------
# Idempotency, superseded jobs, legacy comments
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retry_after_publish_failure_reuses_snapshot_and_never_duplicates(db_session):
    pr, _ = await make_pr(db_session)
    pr = await db_session.get(PullRequest, pr.id)
    pr.head_sha = "sha-1"
    await db_session.commit()
    _, job, _ = await ReviewService(db_session).ensure_review_and_job(
        pull_request_id=pr.id, repository_id=pr.repository_id, commit_sha="sha-1"
    )
    with GitHub() as gh:
        gh.get_diff.return_value = file_diff("a.py", A_LINES)
        real_create = gh.create_review.side_effect
        gh.create_review.side_effect = [RuntimeError("github down"), None]

        pub = make_publisher(db_session, [finding("a.py", 3, "Command injection")])
        with pytest.raises(Exception):
            await pub.execute_review_job(job.id)
        assert (await db_session.get(ReviewJob, job.id, populate_existing=True)).status == "queued"

        gh.create_review.side_effect = real_create
        pub2 = make_publisher(db_session, [finding("a.py", 3, "Command injection"), finding("a.py", 1, "Another")])
        result = await pub2.execute_review_job(job.id, ignore_backoff=True)

    assert result["status"] == "completed"
    pub2.pipeline.run.assert_not_called()  # analysis is not repeated after reconciliation
    assert result["new_findings_count"] == 1 and result["inline_published"] == 1
    assert len(await identities(db_session, pr.id)) == 1
    assert gh.create_review.call_count == 2  # one failed attempt + one successful post


@pytest.mark.asyncio
async def test_superseded_job_is_cancelled_without_analysis_or_publication(db_session):
    pr, _ = await make_pr(db_session)
    pr = await db_session.get(PullRequest, pr.id)
    pr.head_sha = "sha-1"
    await db_session.commit()
    review, job, _ = await ReviewService(db_session).ensure_review_and_job(
        pull_request_id=pr.id, repository_id=pr.repository_id, commit_sha="sha-1"
    )
    pr.head_sha = "sha-2"  # a newer push landed before the worker picked the job up
    await db_session.commit()
    with GitHub() as gh:
        pub = make_publisher(db_session, [finding("a.py", 3, "Command injection")])
        result = await pub.execute_review_job(job.id)

    assert result["status"] == "superseded"
    pub.pipeline.run.assert_not_called()
    gh.create_review.assert_not_called()
    fresh_job = await db_session.get(ReviewJob, job.id, populate_existing=True)
    assert fresh_job.status == "cancelled" and fresh_job.error_code == "superseded"
    assert "superseded" in runner.status_detail(fresh_job)
    assert (await db_session.get(Review, review.id, populate_existing=True)).status == "superseded"


@pytest.mark.asyncio
async def test_resolution_retry_does_not_reply_twice(db_session):
    pr, repo = await make_pr(db_session)
    ident = FindingIdentity(
        pull_request_id=pr.id, repository_id=repo.id, fingerprint="a" * 64, status="resolved",
        file_path="a.py", line_start=1, line_end=1, category="security", severity="low", title="t",
        github_comment_id=55, github_resolution_state="none",
    )
    db_session.add(ident)
    await db_session.commit()
    pub = GitHubReviewPublisher(db_session)
    with GitHub() as gh:
        gh.find_thread.side_effect = RuntimeError("graphql down")
        await pub._resolve_fixed_threads(1, "acme", "web", 11, "sha-9", [{"identity_id": ident.id}])
        assert (await db_session.get(FindingIdentity, ident.id, populate_existing=True)).github_resolution_state == "replied"
        gh.find_thread.side_effect = None
        await pub._resolve_fixed_threads(1, "acme", "web", 11, "sha-9", [{"identity_id": ident.id}])
    assert gh.reply.await_count == 1
    assert (await db_session.get(FindingIdentity, ident.id, populate_existing=True)).github_resolution_state == "resolved"


async def _add_legacy_review(db_session, pr, *, published: bool = True):
    db_session.add(
        Review(
            pull_request_id=pr.id,
            repository_id=pr.repository_id,
            commit_sha="legacy-sha",
            status="completed",
            github_review_id=4242 if published else None,
        )
    )
    await db_session.commit()


@pytest.mark.asyncio
async def test_legacy_comment_markers_prevent_duplicates(db_session):
    pr, _ = await make_pr(db_session)
    await _add_legacy_review(db_session, pr)
    legacy_finding = finding("a.py", 3, "Command injection")
    with GitHub() as gh:
        from app.review_engine.github_formatter import GitHubReviewFormatter

        gh.get_comments.return_value = [
            {"id": 1, "body": f"<!-- revora-fingerprint: {GitHubReviewFormatter.legacy_fingerprint(legacy_finding)} -->"}
        ]
        result, _ = await push(
            db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES),
            [legacy_finding, finding("a.py", 1, "Unused import os", category="code_quality")],
        )
    assert result["inline_published"] == 1
    assert "Unused import" in gh.last_review_kwargs()["comments"][0]["body"]


@pytest.mark.asyncio
async def test_legacy_comment_scan_failure_posts_no_inline_comments(db_session):
    pr, _ = await make_pr(db_session)
    await _add_legacy_review(db_session, pr)
    with GitHub() as gh:
        gh.get_comments.side_effect = RuntimeError("cannot list")
        result, _ = await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
    assert result["status"] == "completed" and result["inline_published"] == 0
    assert gh.create_review.call_count == 1  # summary still published


@pytest.mark.asyncio
async def test_unpublished_unreconciled_review_is_not_treated_as_legacy(db_session):
    """A review that completed without posting (e.g. no diff) left no legacy markers to scan for."""
    pr, _ = await make_pr(db_session)
    await _add_legacy_review(db_session, pr, published=False)
    with GitHub() as gh:
        gh.get_comments.side_effect = RuntimeError("cannot list")
        result, _ = await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
    gh.get_comments.assert_not_called()
    assert result["inline_published"] == 1


@pytest.mark.asyncio
async def test_same_push_executed_twice_posts_one_comment_set(db_session):
    pr, _ = await make_pr(db_session)
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
        # Webhook redelivery of the same push: the completed review is not re-run.
        review, job, created = await ReviewService(db_session).ensure_review_and_job(
            pull_request_id=pr.id, repository_id=pr.repository_id, commit_sha="sha-1", rerun_completed=False
        )
    assert job is None and created is False
    assert gh.create_review.call_count == 1 and len(gh.posted_comment_bodies) == 1


# --------------------------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_review_api_exposes_lifecycle_and_resolved_findings(client, db_session, auth_headers):
    pr, _ = await make_pr(db_session, org_id="test-org-id")
    fixed = ["import subprocess", "def run(cmd):", "    subprocess.run([cmd], check=True)", "    return True"]
    with GitHub() as gh:
        await push(db_session, gh, pr, "sha-1", file_diff("a.py", A_LINES), [finding("a.py", 3, "Command injection")])
        await push(db_session, gh, pr, "sha-2", file_diff("a.py", fixed), [], compare_files=changed("a.py"))
    review2 = (await db_session.execute(select(Review).where(Review.commit_sha == "sha-2"))).scalar_one()

    resp = await client.get(f"/api/v1/reviews/{review2.id}", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["review_scope"] == "incremental" and body["resolved_findings_count"] == 1
    assert body["base_commit_sha"] == "sha-1"

    resp = await client.get(f"/api/v1/reviews/{review2.id}/resolved-findings", headers=auth_headers)
    assert resp.status_code == 200
    resolved = resp.json()
    assert len(resolved) == 1 and resolved[0]["file_path"] == "a.py" and resolved[0]["status"] == "resolved"

    review1 = (await db_session.execute(select(Review).where(Review.commit_sha == "sha-1"))).scalar_one()
    resp = await client.get("/api/v1/findings", params={"review_id": review1.id}, headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert items[0]["occurrence_state"] == "new" and items[0]["identity_id"]


@pytest.mark.asyncio
async def test_resolved_findings_api_enforces_tenant_isolation(client, db_session, auth_headers):
    pr, _ = await make_pr(db_session, org_id="other-org-id")
    review = Review(pull_request_id=pr.id, repository_id=pr.repository_id, commit_sha="sha-x", status="completed")
    db_session.add(review)
    await db_session.commit()
    resp = await client.get(f"/api/v1/reviews/{review.id}/resolved-findings", headers=auth_headers)
    assert resp.status_code in (403, 404)
    resp = await client.get(f"/api/v1/reviews/{uuid.uuid4()}/resolved-findings", headers=auth_headers)
    assert resp.status_code == 404


# --------------------------------------------------------------------------------------------
# Migration 0009
# --------------------------------------------------------------------------------------------


def test_migration_0009_round_trips(tmp_path, monkeypatch):
    import sqlite3

    from alembic.config import Config

    from alembic import command

    db_file = tmp_path / "mig.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "0008_digest_last_sent_at")
    conn = sqlite3.connect(db_file)
    now = "2026-11-01 00:00:00"
    conn.execute(
        "INSERT INTO reviews (id, pull_request_id, repository_id, commit_sha, status, total_findings, "
        "critical_findings, high_findings, created_at, updated_at) VALUES ('r1', 'pr1', 'repo1', 'sha1', 'completed', 0, 0, 0, ?, ?)",
        (now, now),
    )
    conn.commit()
    conn.close()

    command.upgrade(cfg, "head")
    conn = sqlite3.connect(db_file)
    row = conn.execute(
        "SELECT review_scope, new_findings_count, resolved_findings_count, reconciled_at FROM reviews WHERE id='r1'"
    ).fetchone()
    assert row == (None, 0, 0, None)  # existing reviews stay valid (legacy, not reconciled)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(review_findings)")}
    assert {"fingerprint", "anchor_hash", "identity_id", "occurrence_state"} <= cols
    assert conn.execute("SELECT count(*) FROM finding_identities").fetchone() == (0,)
    conn.close()

    command.downgrade(cfg, "0008_digest_last_sent_at")
    conn = sqlite3.connect(db_file)
    assert "finding_identities" not in {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "review_scope" not in {r[1] for r in conn.execute("PRAGMA table_info(reviews)")}
    conn.close()
    command.upgrade(cfg, "head")
