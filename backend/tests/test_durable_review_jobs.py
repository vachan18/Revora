"""Durable, idempotent background review execution (Issue #113).

Covers: atomic claim / duplicate delivery, retry + backoff + dead-letter, lease loss, stale-job recovery,
GitHub publication idempotency across retries and crashes, error sanitization, dispatch, config validation,
and the reviews/job service helpers.
"""

import asyncio
import secrets
import uuid
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select, update

from app.core.config import Settings, settings
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.review_job import ReviewJob
from app.models.review_publication import ReviewPublication
from app.review_engine.schemas import ReviewEngineResult, ReviewSummary
from app.services import review_job_runner as runner
from app.services.github_review_publisher import GitHubReviewPublisher
from app.services.review_service import ReviewService

DIFF = "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1,1 +1,2 @@\n x=1\n+y=2\n"
SECRET_TEXT = "ghs_SUPERSECRETTOKEN123 postgres://user:pw@db/internal"


async def make_job(db_session, *, with_install=True, org_id=None, **job_kwargs):
    uid = uuid.uuid4().hex[:10]
    org = Organization(name="Acme", slug=f"acme-{uid}", **({"id": org_id} if org_id else {}))
    db_session.add(org)
    await db_session.flush()
    install_id = None
    if with_install:
        install = GitHubInstallation(installation_id=int(uid, 16) % 10**9, organization_id=org.id, account_login="acme", is_active=True)
        db_session.add(install)
        await db_session.flush()
        install_id = install.id
    repo = Repository(
        organization_id=org.id,
        name="web",
        full_name=f"acme/web-{uid}",
        owner_login="acme",
        default_branch="main",
        github_repo_id=int(uid, 16) % 10**9,
        installation_id=install_id,
    )
    db_session.add(repo)
    await db_session.flush()
    pr = PullRequest(
        repository_id=repo.id,
        pr_number=7,
        title="t",
        author_login="dev",
        source_branch="f",
        target_branch="main",
        head_sha="sha-7",
        base_sha="sha-0",
    )
    db_session.add(pr)
    await db_session.flush()
    review = Review(pull_request_id=pr.id, repository_id=repo.id, commit_sha=pr.head_sha, status="pending")
    db_session.add(review)
    await db_session.flush()
    job = ReviewJob(repository_id=repo.id, pull_request_id=pr.id, review_id=review.id, status="queued", **job_kwargs)
    db_session.add(job)
    await db_session.commit()
    return job, review, repo, pr


async def reload_job(db_session, job_id) -> ReviewJob:
    return (
        await db_session.execute(select(ReviewJob).where(ReviewJob.id == job_id).execution_options(populate_existing=True))
    ).scalar_one()


def engine_result() -> ReviewEngineResult:
    summary = ReviewSummary(conclusion="approved", summary_markdown="ok", duration_ms=1)
    return ReviewEngineResult(commit_sha="sha-7", findings=[], summary=summary)


class GitHubMocks:
    """Patch every GitHub call the publisher makes and expose call counts."""

    def __init__(self):
        base = "app.integrations.github.github_service."
        self.create_check_run = AsyncMock(return_value={"id": 9001})
        self.update_check_run = AsyncMock(return_value={})
        self.create_commit_status = AsyncMock(return_value={})
        self.get_diff = AsyncMock(return_value=DIFF)
        self.get_comments = AsyncMock(return_value=[])
        self.get_reviews = AsyncMock(return_value=[])
        self.create_review = AsyncMock(return_value={"id": 5150})
        self._patches = [
            patch(base + "create_check_run", self.create_check_run),
            patch(base + "update_check_run", self.update_check_run),
            patch(base + "create_commit_status", self.create_commit_status),
            patch(base + "get_pull_request_diff", self.get_diff),
            patch(base + "get_pull_request_comments", self.get_comments),
            patch(base + "get_pull_request_reviews", self.get_reviews),
            patch(base + "create_pull_request_review", self.create_review),
        ]

    def __enter__(self):
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self._patches:
            p.stop()


def publisher_with_engine(db_session) -> GitHubReviewPublisher:
    pub = GitHubReviewPublisher(db_session)
    pub.pipeline.run = AsyncMock(return_value=engine_result())
    return pub


# --------------------------------------------------------------------------------------------
# Claim / duplicate delivery
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_only_one_claim_wins_and_completed_job_is_not_reclaimable(db_session):
    job, *_ = await make_job(db_session)
    assert await runner.claim(db_session, job.id, "worker-a") is True
    assert await runner.claim(db_session, job.id, "worker-b") is False  # live lease held by worker-a

    assert await runner.complete(db_session, job.id, "worker-a") is True
    assert await runner.claim(db_session, job.id, "worker-b") is False
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "completed"
    assert fresh.attempt_count == 1


@pytest.mark.asyncio
async def test_claim_respects_backoff_unless_ignored(db_session):
    job, *_ = await make_job(db_session)
    future = runner.utcnow() + timedelta(minutes=5)
    await db_session.execute(update(ReviewJob).where(ReviewJob.id == job.id).values(next_retry_at=future))
    await db_session.commit()

    assert await runner.claim(db_session, job.id, "w") is False
    assert await runner.claim(db_session, job.id, "w", ignore_backoff=True) is True


@pytest.mark.asyncio
async def test_claim_refuses_when_attempts_exhausted(db_session):
    job, *_ = await make_job(db_session, attempt_count=3, max_attempts=3)
    assert await runner.claim(db_session, job.id, "w") is False


# --------------------------------------------------------------------------------------------
# Retry, backoff, dead letter, lease loss
# --------------------------------------------------------------------------------------------


def test_backoff_is_exponential_capped_and_jittered():
    base = settings.REVIEW_JOB_RETRY_BASE_SECONDS
    cap = settings.REVIEW_JOB_RETRY_MAX_SECONDS
    d1, d2, d3 = (runner.compute_backoff_seconds(n) for n in (1, 2, 3))
    assert base <= d1 <= base * 1.1
    assert base * 2 <= d2 <= base * 2 * 1.1
    assert base * 4 <= d3 <= base * 4 * 1.1
    assert runner.compute_backoff_seconds(50) <= cap * 1.1


@pytest.mark.asyncio
async def test_retryable_failure_requeues_with_backoff_then_dead_letters(db_session):
    job, review, *_ = await make_job(db_session, max_attempts=2)

    assert await runner.claim(db_session, job.id, "w1")
    outcome = await runner.record_failure(db_session, job.id, "w1", runner.failure_for_code("timeout"))
    assert outcome == "queued"
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "queued" and fresh.error_code == "timeout"
    assert fresh.next_retry_at is not None and fresh.celery_task_id is None
    assert fresh.locked_by is None and fresh.lease_expires_at is None
    assert "Retrying" in runner.status_detail(fresh)

    # Second (final) attempt fails -> dead letter
    assert await runner.claim(db_session, job.id, "w2", ignore_backoff=True)
    outcome = await runner.record_failure(db_session, job.id, "w2", runner.failure_for_code("timeout"))
    assert outcome == "dead_letter"
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "dead_letter" and fresh.dead_lettered_at is not None
    assert "Dead-lettered" in runner.status_detail(fresh)
    await db_session.refresh(review)
    assert review.status == "failed"
    # A dead-lettered job is never claimed again
    assert await runner.claim(db_session, job.id, "w3", ignore_backoff=True) is False


@pytest.mark.asyncio
async def test_non_retryable_failure_is_terminal(db_session):
    job, *_ = await make_job(db_session)
    await runner.claim(db_session, job.id, "w")
    outcome = await runner.record_failure(db_session, job.id, "w", runner.failure_for_code("invalid_job", retryable=False))
    assert outcome == "failed"
    assert (await reload_job(db_session, job.id)).status == "failed"


@pytest.mark.asyncio
async def test_worker_that_lost_its_lease_cannot_overwrite_state(db_session):
    job, *_ = await make_job(db_session)
    await runner.claim(db_session, job.id, "old-worker")
    # Lease expires and another worker takes over
    await db_session.execute(
        update(ReviewJob).where(ReviewJob.id == job.id).values(lease_expires_at=runner.utcnow() - timedelta(seconds=1))
    )
    await db_session.commit()
    assert await runner.claim(db_session, job.id, "new-worker") is True

    assert await runner.heartbeat(db_session, job.id, "old-worker") is False
    assert await runner.complete(db_session, job.id, "old-worker") is False
    assert await runner.record_failure(db_session, job.id, "old-worker", runner.failure_for_code("timeout")) is None
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "processing" and fresh.locked_by == "new-worker"


def test_failure_classification_never_echoes_exception_text():
    class SoftTimeLimitExceeded(Exception):
        pass

    cases = [
        (SoftTimeLimitExceeded(SECRET_TEXT), "timeout", True),
        (asyncio.TimeoutError(SECRET_TEXT), "timeout", True),
        (runner.PublishError(SECRET_TEXT), "publish_failed", True),
        (RuntimeError(SECRET_TEXT), "internal_error", True),
    ]
    for exc, code, retryable in cases:
        info = runner.classify_failure(exc)
        assert (info.code, info.retryable) == (code, retryable)
        assert "ghs_" not in info.message and "postgres" not in info.message


# --------------------------------------------------------------------------------------------
# Stale job recovery
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sweeper_requeues_expired_lease_and_dead_letters_exhausted(db_session):
    stale, *_ = await make_job(db_session)
    exhausted, *_ = await make_job(db_session, max_attempts=1)
    healthy, *_ = await make_job(db_session)
    for j in (stale, exhausted, healthy):
        assert await runner.claim(db_session, j.id, f"w-{j.id}")
    await db_session.execute(
        update(ReviewJob)
        .where(ReviewJob.id.in_([stale.id, exhausted.id]))
        .values(lease_expires_at=runner.utcnow() - timedelta(minutes=1))
    )
    await db_session.commit()

    requeued, dead = await runner.recover_stale_jobs(db_session)
    assert (requeued, dead) == (1, 1)
    assert (await reload_job(db_session, stale.id)).status == "queued"
    assert (await reload_job(db_session, stale.id)).error_code == "lease_expired"
    assert (await reload_job(db_session, exhausted.id)).status == "dead_letter"
    assert (await reload_job(db_session, healthy.id)).status == "processing"  # live lease untouched


@pytest.mark.asyncio
async def test_legacy_processing_job_without_lease_is_recovered_after_grace(db_session):
    job, *_ = await make_job(db_session)
    old = runner.utcnow() - timedelta(seconds=settings.REVIEW_JOB_LEASE_SECONDS + 60)
    await db_session.execute(
        update(ReviewJob).where(ReviewJob.id == job.id).values(status="processing", updated_at=old, lease_expires_at=None)
    )
    await db_session.commit()
    requeued, _ = await runner.recover_stale_jobs(db_session)
    assert requeued == 1


@pytest.mark.asyncio
async def test_find_dispatchable_jobs_picks_undispatched_and_ignores_fresh_or_not_due(db_session):
    old = runner.utcnow() - timedelta(minutes=10)
    undispatched, *_ = await make_job(db_session)
    fresh, *_ = await make_job(db_session)
    not_due, *_ = await make_job(db_session)
    dispatched_recent, *_ = await make_job(db_session)
    await db_session.execute(update(ReviewJob).where(ReviewJob.id == undispatched.id).values(updated_at=old))
    await db_session.execute(
        update(ReviewJob)
        .where(ReviewJob.id == not_due.id)
        .values(updated_at=old, next_retry_at=runner.utcnow() + timedelta(minutes=5))
    )
    await db_session.execute(
        update(ReviewJob)
        .where(ReviewJob.id == dispatched_recent.id)
        .values(celery_task_id="t-1", queued_at=runner.utcnow(), updated_at=old)
    )
    await db_session.commit()

    ids = {row[0] for row in await runner.find_dispatchable_jobs(db_session)}
    assert undispatched.id in ids
    assert fresh.id not in ids  # inside the grace period
    assert not_due.id not in ids  # backoff not elapsed
    assert dispatched_recent.id not in ids  # a live task exists


# --------------------------------------------------------------------------------------------
# Publisher: duplicate delivery and GitHub publication idempotency
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_duplicate_task_delivery_publishes_once(db_session):
    job, review, *_ = await make_job(db_session)
    with GitHubMocks() as gh:
        first = await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w1")
        second = await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w2")

    assert first["status"] == "completed"
    assert second["status"] == "skipped" and second["job_status"] == "completed"
    assert gh.create_review.await_count == 1
    assert gh.create_check_run.await_count == 1
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "completed" and fresh.attempt_count == 1
    assert (await db_session.get(Review, review.id)).github_review_id == 5150


@pytest.mark.asyncio
async def test_crash_after_publish_then_retry_does_not_duplicate_github_output(db_session):
    job, review, *_ = await make_job(db_session)
    with GitHubMocks() as gh:
        # Attempt 1: GitHub review is posted, then the worker "crashes" while finalizing.
        with patch.object(runner, "complete", AsyncMock(side_effect=RuntimeError("worker crashed"))):
            with pytest.raises(RuntimeError):
                await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w1")
        after_crash = await reload_job(db_session, job.id)
        assert after_crash.status == "queued" and after_crash.next_retry_at is not None

        # Attempt 2 (redelivery after backoff)
        result = await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w2", ignore_backoff=True)

    assert result["status"] == "completed"
    assert gh.create_review.await_count == 1  # never re-posted
    assert gh.create_check_run.await_count == 1  # check run reused
    assert gh.update_check_run.await_args.kwargs["check_run_id"] == 9001
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "completed" and fresh.attempt_count == 2


@pytest.mark.asyncio
async def test_pending_ledger_with_review_already_on_github_is_adopted_not_reposted(db_session):
    job, review, *_ = await make_job(db_session)
    # Previous attempt wrote 'pending' then died before recording the GitHub response.
    db_session.add(ReviewPublication(review_id=review.id, kind="review", state="pending"))
    await db_session.commit()
    marker = f"<!-- revora-review:{review.id} -->"
    with GitHubMocks() as gh:
        gh.get_reviews.return_value = [{"id": 31337, "body": f"summary\n\n{marker}"}]
        result = await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w")

    assert result["status"] == "completed"
    gh.create_review.assert_not_awaited()
    assert (await db_session.get(Review, review.id)).github_review_id == 31337
    pub = (await db_session.execute(select(ReviewPublication).where(ReviewPublication.kind == "review"))).scalar_one()
    assert pub.state == "published" and pub.external_id == 31337


@pytest.mark.asyncio
async def test_publish_failure_is_retried_not_silently_completed(db_session):
    job, review, *_ = await make_job(db_session)
    with GitHubMocks() as gh:
        gh.create_review.side_effect = RuntimeError(SECRET_TEXT)
        with pytest.raises(runner.PublishError):
            await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w1")

        fresh = await reload_job(db_session, job.id)
        assert fresh.status == "queued" and fresh.error_code == "publish_failed"
        assert SECRET_TEXT not in (fresh.error_message or "")
        assert "ghs_" not in (fresh.error_message or "")

        # Retry succeeds; the 'pending' ledger row forces a GitHub lookup before re-posting.
        gh.create_review.side_effect = None
        gh.create_review.return_value = {"id": 777}
        result = await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w2", ignore_backoff=True)

    assert result["status"] == "completed"
    gh.get_reviews.assert_awaited()
    assert (await reload_job(db_session, job.id)).status == "completed"


@pytest.mark.asyncio
async def test_unverifiable_prior_publish_blocks_repost(db_session):
    """If GitHub cannot be asked whether a review already exists, do NOT risk a duplicate: retry later."""
    job, review, *_ = await make_job(db_session)
    db_session.add(ReviewPublication(review_id=review.id, kind="review", state="pending"))
    await db_session.commit()
    with GitHubMocks() as gh:
        gh.get_reviews.side_effect = RuntimeError("github 502")
        with pytest.raises(runner.PublishError):
            await publisher_with_engine(db_session).execute_review_job(job.id, worker_id="w")
    gh.create_review.assert_not_awaited()
    assert (await reload_job(db_session, job.id)).status == "queued"


@pytest.mark.asyncio
async def test_failure_error_text_is_sanitized_in_job_notification_and_logs(db_session, caplog):
    job, *_ = await make_job(db_session, max_attempts=1)
    pub = GitHubReviewPublisher(db_session)
    pub.pipeline.run = AsyncMock(side_effect=RuntimeError(SECRET_TEXT))
    with GitHubMocks(), caplog.at_level("DEBUG"), pytest.raises(RuntimeError):
        await pub.execute_review_job(job.id, worker_id="w")

    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "dead_letter"
    assert fresh.error_code == "internal_error"
    assert "ghs_" not in fresh.error_message and "postgres" not in fresh.error_message
    assert "ghs_" not in caplog.text and "postgres://" not in caplog.text
    assert "Traceback" not in caplog.text


@pytest.mark.asyncio
async def test_terminal_failure_does_not_leave_check_run_in_progress(db_session):
    job, *_ = await make_job(db_session, max_attempts=1)
    pub = GitHubReviewPublisher(db_session)
    pub.pipeline.run = AsyncMock(side_effect=RuntimeError("boom"))
    with GitHubMocks() as gh, pytest.raises(RuntimeError):
        await pub.execute_review_job(job.id, worker_id="w")
    kwargs = gh.update_check_run.await_args.kwargs
    assert kwargs["status"] == "completed" and kwargs["conclusion"] == "neutral"


@pytest.mark.asyncio
async def test_retry_does_not_duplicate_findings(db_session):
    from app.review_engine.pipeline import ReviewPipeline

    job, review, repo, pr = await make_job(db_session)
    summary = engine_result().summary
    for _ in range(2):  # same review persisted twice (retry / redelivery)
        await ReviewPipeline()._persist_results(
            db_session, review.id, repo.id, pr.id, pr.head_sha, [], summary, duration_ms=1
        )
    rows = (await db_session.execute(select(ReviewFinding).where(ReviewFinding.review_id == review.id))).scalars().all()
    assert rows == []
    # persistence must not mark the review completed; the runner does that after publication
    assert (await db_session.get(Review, review.id)).status == "pending"


@pytest.mark.asyncio
async def test_persist_failure_is_raised_not_swallowed(db_session):
    from app.review_engine.pipeline import ReviewPipeline

    job, review, repo, pr = await make_job(db_session)
    bad_finding = MagicMock()
    bad_finding.title = None  # forces a failure while building the row
    with pytest.raises(Exception):
        await ReviewPipeline()._persist_results(
            db_session, review.id, repo.id, pr.id, pr.head_sha, [bad_finding], engine_result().summary, duration_ms=1
        )


# --------------------------------------------------------------------------------------------
# Service helper: one review per commit, one active job per review
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ensure_review_and_job_is_idempotent(db_session):
    job, review, repo, pr = await make_job(db_session)
    svc = ReviewService(db_session)
    kwargs = dict(pull_request_id=pr.id, repository_id=repo.id, commit_sha=pr.head_sha)

    r1, j1, created1 = await svc.ensure_review_and_job(**kwargs)
    assert (r1.id, j1.id, created1) == (review.id, job.id, False)  # active job reused

    await runner.claim(db_session, job.id, "w")
    await runner.record_failure(db_session, job.id, "w", runner.failure_for_code("invalid_job", retryable=False))
    r2, j2, created2 = await svc.ensure_review_and_job(**kwargs)
    assert r2.id == review.id and created2 is True and j2.id != job.id  # re-trigger after a terminal failure
    assert j2.max_attempts == settings.REVIEW_JOB_MAX_ATTEMPTS

    await runner.claim(db_session, j2.id, "w")
    review_row = await db_session.get(Review, review.id)
    review_row.status = "completed"
    await runner.complete(db_session, j2.id, "w")
    r3, j3, created3 = await svc.ensure_review_and_job(**kwargs, rerun_completed=False)
    assert (j3, created3) == (None, False)  # webhook redelivery of a completed commit does nothing

    count = len((await db_session.execute(select(Review).where(Review.pull_request_id == pr.id))).scalars().all())
    assert count == 1


# --------------------------------------------------------------------------------------------
# Dispatch
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dispatch_records_task_id_and_sends_to_celery(db_session):
    from app.workers import dispatch

    job, *_ = await make_job(db_session)
    sent = MagicMock()
    with patch.object(settings, "USE_CELERY", True), patch("app.workers.tasks.process_review_job.apply_async", sent):
        assert await dispatch.enqueue_review_job(db_session, job.id, job.repository_id, job.pull_request_id) is True

    fresh = await reload_job(db_session, job.id)
    assert fresh.celery_task_id and fresh.queued_at is not None
    assert sent.call_args.kwargs["task_id"] == fresh.celery_task_id
    assert sent.call_args.kwargs["args"] == [job.id, job.repository_id, job.pull_request_id]


@pytest.mark.asyncio
async def test_dispatch_broker_down_leaves_job_queued_for_the_sweeper(db_session):
    from app.workers import dispatch

    job, *_ = await make_job(db_session)
    with (
        patch.object(settings, "USE_CELERY", True),
        patch("app.workers.tasks.process_review_job.apply_async", side_effect=ConnectionError("redis down")),
    ):
        assert await dispatch.enqueue_review_job(db_session, job.id, job.repository_id, job.pull_request_id) is False

    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "queued" and fresh.celery_task_id is None  # durable; sweeper will dispatch


@pytest.mark.asyncio
async def test_local_dispatch_keeps_strong_reference_until_done(db_session):
    from app.workers import dispatch

    job, *_ = await make_job(db_session)
    release = asyncio.Event()

    async def slow(_job_id):
        await release.wait()

    with patch.object(settings, "USE_CELERY", False), patch.object(dispatch, "_run_local", slow):
        await dispatch.enqueue_review_job(db_session, job.id, job.repository_id, job.pull_request_id)
        assert len(dispatch._local_tasks) == 1
        release.set()
        await asyncio.sleep(0.05)
    assert len(dispatch._local_tasks) == 0


def test_celery_is_configured_for_durable_delivery():
    from app.workers.celery_app import celery_app

    conf = celery_app.conf
    assert conf.task_acks_late is True
    assert conf.task_reject_on_worker_lost is True
    assert conf.worker_prefetch_multiplier == 1
    assert conf.broker_transport_options["visibility_timeout"] > settings.REVIEW_JOB_HARD_TIME_LIMIT_SECONDS
    assert "recover-stale-review-jobs" in conf.beat_schedule


def test_process_review_job_task_never_raises_so_broker_does_not_double_retry():
    from app.workers.tasks import process_review_job

    with patch(
        "app.services.github_review_publisher.GitHubReviewPublisher.execute_review_job",
        new_callable=AsyncMock,
        side_effect=RuntimeError(SECRET_TEXT),
    ):
        result = process_review_job("job-x", "repo-x", "pr-x")
    assert result["status"] == "error" and result["error_type"] == "RuntimeError"
    assert "ghs_" not in str(result)


# --------------------------------------------------------------------------------------------
# Configuration safety
# --------------------------------------------------------------------------------------------

# A valid hosted configuration (Issue #224): random keys and a PostgreSQL URL (never connected).
_SECURE = dict(
    _env_file=None,
    SECRET_KEY=secrets.token_urlsafe(48),
    ENCRYPTION_KEY=secrets.token_urlsafe(48),
    DATABASE_URL=f"postgresql+asyncpg://revora:{secrets.token_urlsafe(24)}@db:5432/revora",
)


@pytest.mark.parametrize("env", ["uat", "staging", "production", "prod"])
def test_hosted_environments_require_celery(env):
    with pytest.raises(ValueError, match="USE_CELERY"):
        Settings(ENVIRONMENT=env, USE_CELERY=False, **_SECURE)
    assert Settings(ENVIRONMENT=env, USE_CELERY=True, **_SECURE).is_hosted


def test_development_may_run_without_celery():
    assert Settings(ENVIRONMENT="development", USE_CELERY=False, **_SECURE).is_hosted is False


def test_lease_must_cover_several_heartbeats():
    # The lease no longer has to outlive the hard time limit: a heartbeat renews it (Issue #183).
    with pytest.raises(ValueError, match="LEASE"):
        Settings(REVIEW_JOB_LEASE_SECONDS=30, REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS=20, **_SECURE)
    assert Settings(
        REVIEW_JOB_LEASE_SECONDS=100,
        REVIEW_JOB_SOFT_TIME_LIMIT_SECONDS=150,
        REVIEW_JOB_HARD_TIME_LIMIT_SECONDS=200,
        **_SECURE,
    )


# --------------------------------------------------------------------------------------------
# API: actionable status, manual execution, metrics
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_status_endpoint_exposes_actionable_state_without_raw_errors(client, db_session, auth_headers):
    job, *_ = await make_job(db_session, org_id="test-org-id", max_attempts=1)
    await runner.claim(db_session, job.id, "w")
    await runner.record_failure(db_session, job.id, "w", runner.classify_failure(RuntimeError(SECRET_TEXT)))

    body = (await client.get(f"/api/v1/reviews/jobs/{job.id}/status", headers=auth_headers)).json()
    assert body["status"] == "dead_letter"
    assert body["error_code"] == "internal_error"
    assert body["max_attempts"] == 1 and body["attempt_count"] == 1
    assert body["dead_lettered_at"] is not None
    assert "Dead-lettered" in body["status_detail"]
    assert "ghs_" not in str(body) and "postgres" not in str(body)


@pytest.mark.asyncio
async def test_status_endpoint_shows_retry_schedule(client, db_session, auth_headers):
    job, *_ = await make_job(db_session, org_id="test-org-id")
    await runner.claim(db_session, job.id, "w")
    await runner.record_failure(db_session, job.id, "w", runner.failure_for_code("timeout"))

    body = (await client.get(f"/api/v1/reviews/jobs/{job.id}/status", headers=auth_headers)).json()
    assert body["status"] == "queued" and body["next_retry_at"] is not None
    assert body["status_detail"].startswith("Retrying in")


@pytest.mark.asyncio
async def test_status_endpoint_enforces_tenant_isolation(client, db_session, auth_headers):
    job, *_ = await make_job(db_session)  # belongs to a different organization than the caller
    resp = await client.get(f"/api/v1/reviews/jobs/{job.id}/status", headers=auth_headers)
    assert resp.status_code in (403, 404)


@pytest.mark.asyncio
async def test_manual_execute_never_reruns_completed_job(client, db_session, auth_headers):
    job, *_ = await make_job(db_session, org_id="test-org-id")
    with GitHubMocks() as gh, patch(
        "app.services.github_review_publisher.ReviewPipeline.run", AsyncMock(return_value=engine_result())
    ):
        first = await client.post(f"/api/v1/reviews/jobs/{job.id}/execute", headers=auth_headers)
        second = await client.post(f"/api/v1/reviews/jobs/{job.id}/execute", headers=auth_headers)
    assert first.status_code == 200 and first.json()["status"] == "completed"
    assert second.status_code == 409
    assert gh.create_review.await_count == 1


@pytest.mark.asyncio
async def test_publish_endpoint_is_idempotent_per_commit(client, db_session, auth_headers):
    job, review, repo, pr = await make_job(db_session, org_id="test-org-id")
    with GitHubMocks() as gh, patch(
        "app.services.github_review_publisher.ReviewPipeline.run", AsyncMock(return_value=engine_result())
    ):
        r1 = await client.post(f"/api/v1/reviews/pr/{pr.id}/publish", headers=auth_headers)
        r2 = await client.post(f"/api/v1/reviews/pr/{pr.id}/publish", headers=auth_headers)
    assert r1.status_code == 200 and r1.json()["status"] == "completed"
    assert r2.status_code == 200  # re-trigger on the same commit reuses the review (unique constraint)
    assert gh.create_review.await_count == 1  # and never posts a second review
    reviews = (await db_session.execute(select(Review).where(Review.pull_request_id == pr.id))).scalars().all()
    assert len(reviews) == 1


@pytest.mark.asyncio
async def test_metrics_report_queue_depth_and_durations(client, db_session):
    queued, *_ = await make_job(db_session)
    done, *_ = await make_job(db_session)
    dead, *_ = await make_job(db_session, max_attempts=1)
    await runner.claim(db_session, done.id, "w")
    await runner.complete(db_session, done.id, "w")
    await runner.claim(db_session, dead.id, "w")
    await runner.record_failure(db_session, dead.id, "w", runner.failure_for_code("timeout"))

    resp = await client.get("/metrics")
    assert resp.status_code == 200
    text = resp.text
    assert 'revora_review_jobs{status="queued"} 1' in text
    assert 'revora_review_jobs{status="completed"} 1' in text
    assert 'revora_review_jobs{status="dead_letter"} 1' in text
    assert "revora_review_queue_depth 1" in text
    assert "revora_review_job_duration_seconds_count 1" in text
    assert "revora_review_queue_oldest_age_seconds" in text
    assert queued.id not in text and "acme" not in text  # aggregate only, no ids or names


@pytest.mark.asyncio
async def test_metrics_endpoint_requires_token_when_configured_and_is_hidden_in_hosted(client):
    with patch.object(settings, "METRICS_TOKEN", "scrape-token-123"):
        assert (await client.get("/metrics")).status_code == 401
        assert (await client.get("/metrics", headers={"Authorization": "Bearer wrong"})).status_code == 401
        ok = await client.get("/metrics", headers={"Authorization": "Bearer scrape-token-123"})
        assert ok.status_code == 200
    with patch.object(settings, "ENVIRONMENT", "production"), patch.object(settings, "METRICS_TOKEN", None):
        assert (await client.get("/metrics")).status_code == 404  # disabled until a token is configured


# --------------------------------------------------------------------------------------------
# Webhook: redelivery and concurrent duplicates
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_concurrent_duplicate_delivery_is_ignored_not_500(db_session):
    from app.services.webhook_service import DuplicateDeliveryError, WebhookService

    svc = WebhookService(db_session)
    await svc.record_delivery("d-1", "pull_request", "opened", {"a": 1})
    with pytest.raises(DuplicateDeliveryError):
        await svc.record_delivery("d-1", "pull_request", "opened", {"a": 1})  # a failed race with the first insert


@pytest.mark.asyncio
async def test_failed_delivery_can_be_redelivered_but_processed_one_cannot(db_session):
    from app.services.webhook_service import WebhookService

    svc = WebhookService(db_session)
    await svc.record_delivery("d-2", "pull_request", "opened", {})
    assert await svc.is_duplicate_delivery("d-2") is True  # processing
    await svc.update_delivery_status("d-2", "failed", error_message="boom")
    assert await svc.is_duplicate_delivery("d-2") is False  # GitHub redelivery may retry it
    again = await svc.record_delivery("d-2", "pull_request", "opened", {})
    assert again.status == "processing" and again.error_message is None
    await svc.update_delivery_status("d-2", "processed")
    assert await svc.is_duplicate_delivery("d-2") is True


# --------------------------------------------------------------------------------------------
# Migration 0007
# --------------------------------------------------------------------------------------------


def test_migration_0007_dedupes_reviews_and_round_trips(tmp_path, monkeypatch):
    import sqlite3

    from alembic.config import Config

    from alembic import command

    db_file = tmp_path / "mig.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "0006_notification_foundation")

    conn = sqlite3.connect(db_file)
    now = "2026-11-01 00:00:00"
    insert_review = (
        "INSERT INTO reviews (id, pull_request_id, repository_id, commit_sha, status, total_findings, "
        "critical_findings, high_findings, created_at, updated_at) VALUES (?, 'pr1', 'repo1', 'sha1', 'pending', 0, 0, 0, ?, ?)"
    )
    for rid, created in (("r-old", "2026-11-01 00:00:00"), ("r-new", "2026-11-02 00:00:00")):
        conn.execute(insert_review, (rid, created, created))
    conn.execute(
        "INSERT INTO review_jobs (id, repository_id, pull_request_id, review_id, status, attempt_count, created_at, updated_at) "
        "VALUES ('job-old', 'repo1', 'pr1', 'r-old', 'failed', 1, ?, ?)",
        (now, now),
    )
    conn.commit()
    conn.close()

    command.upgrade(cfg, "head")
    conn = sqlite3.connect(db_file)
    assert [r[0] for r in conn.execute("SELECT id FROM reviews")] == ["r-new"]
    assert conn.execute("SELECT review_id, max_attempts FROM review_jobs WHERE id='job-old'").fetchone() == ("r-new", 5)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(insert_review, ("dup", now, now))
    conn.close()

    command.downgrade(cfg, "0006_notification_foundation")
    command.upgrade(cfg, "head")
