"""Authorized retry of failed / dead-lettered review jobs (Issue #182).

Covers: success for both terminal states, 409 for non-terminal / superseded / stale / orphaned jobs,
role and tenant authorization, never re-posting published GitHub output, audit logging, and the
``latest_job`` summary exposed on reviews.
"""

import json
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models.audit_log import AuditLog
from app.models.review import Review
from app.models.review_job import ReviewJob
from app.models.review_publication import ReviewPublication
from app.schemas.review import ReviewRead
from app.services import review_job_runner as runner
from tests.test_durable_review_jobs import GitHubMocks, engine_result, make_job, reload_job

ORG = "test-org-id"
DISPATCH = "app.workers.dispatch.enqueue_review_job"


def _headers(role: str, organization_id=ORG) -> dict:
    token = create_access_token(subject=f"{role}-user-id", role=role, organization_id=organization_id)
    return {"Authorization": f"Bearer {token}"}


async def _dead_letter_job(db_session, **kwargs):
    job, review, repo, pr = await make_job(db_session, org_id=kwargs.pop("org_id", ORG), max_attempts=1)
    await runner.claim(db_session, job.id, "w")
    await runner.record_failure(db_session, job.id, "w", runner.failure_for_code("timeout"))
    return job, review, repo, pr


async def _failed_job(db_session):
    job, review, repo, pr = await make_job(db_session, org_id=ORG)
    await runner.claim(db_session, job.id, "w")
    await runner.record_failure(db_session, job.id, "w", runner.failure_for_code("not_found", retryable=False))
    return job, review, repo, pr


async def _jobs_for(db_session, review_id):
    return (
        await db_session.execute(
            select(ReviewJob).where(ReviewJob.review_id == review_id).execution_options(populate_existing=True)
        )
    ).scalars().all()


async def _retry_audits(db_session):
    return (
        await db_session.execute(select(AuditLog).where(AuditLog.action == "REVIEW_JOB_RETRIED"))
    ).scalars().all()


# --------------------------------------------------------------------------------------------
# Success
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("make_terminal", [_dead_letter_job, _failed_job], ids=["dead_letter", "failed"])
async def test_retry_creates_and_dispatches_new_job_for_same_review(client, db_session, auth_headers, make_terminal):
    job, review, _repo, _pr = await make_terminal(db_session)
    old = await reload_job(db_session, job.id)
    old_status, old_attempts = old.status, old.attempt_count

    with patch(DISPATCH, AsyncMock(return_value=True)) as dispatch:
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)

    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["previous_job_id"] == job.id
    assert body["review_id"] == review.id
    assert body["job_id"] != job.id
    assert body["status"] == "queued" and body["dispatched"] is True

    new = await reload_job(db_session, body["job_id"])
    assert new.review_id == review.id and new.status == "queued" and new.attempt_count == 0
    dispatch.assert_awaited_once()
    assert dispatch.await_args.args[1:] == (new.id, new.repository_id, new.pull_request_id)

    old = await reload_job(db_session, job.id)
    assert (old.status, old.attempt_count) == (old_status, old_attempts)  # history is preserved
    assert len(await _jobs_for(db_session, review.id)) == 2


@pytest.mark.asyncio
async def test_retry_reports_undispatched_job_for_sweeper(client, db_session, auth_headers):
    job, *_ = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=False)):
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
    assert resp.status_code == 202
    assert resp.json()["dispatched"] is False
    assert (await reload_job(db_session, resp.json()["job_id"])).status == "queued"


@pytest.mark.asyncio
async def test_member_can_retry(client, db_session):
    job, *_ = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=True)):
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=_headers("member"))
    assert resp.status_code == 202


# --------------------------------------------------------------------------------------------
# Conflicts
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("job_status", ["queued", "processing", "completed", "cancelled"])
async def test_non_terminal_or_non_retryable_status_returns_409(client, db_session, auth_headers, job_status):
    job, review, *_ = await make_job(db_session, org_id=ORG)
    job.status = job_status
    await db_session.commit()
    with patch(DISPATCH, AsyncMock(return_value=True)) as dispatch:
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT"
    assert job_status in resp.json()["error"]["message"]
    dispatch.assert_not_awaited()
    assert len(await _jobs_for(db_session, review.id)) == 1


@pytest.mark.asyncio
async def test_second_retry_of_same_job_returns_409(client, db_session, auth_headers):
    job, review, *_ = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=True)):
        first = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
        second = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
    assert first.status_code == 202
    assert second.status_code == 409
    assert len(await _jobs_for(db_session, review.id)) == 2


@pytest.mark.asyncio
async def test_retry_of_stale_job_with_newer_terminal_job_returns_409(client, db_session, auth_headers):
    job, review, *_ = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=True)):
        newer_id = (await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)).json()["job_id"]
    newer = await reload_job(db_session, newer_id)
    newer.status = "dead_letter"
    await db_session.commit()

    with patch(DISPATCH, AsyncMock(return_value=True)):
        stale = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
        latest = await client.post(f"/api/v1/reviews/jobs/{newer_id}/retry", headers=auth_headers)
    assert stale.status_code == 409
    assert latest.status_code == 202


@pytest.mark.asyncio
async def test_retry_for_outdated_commit_returns_409(client, db_session, auth_headers):
    job, review, _repo, pr = await _dead_letter_job(db_session)
    pr.head_sha = "sha-8"  # the PR moved on; a retry would just be cancelled as superseded
    await db_session.commit()
    with patch(DISPATCH, AsyncMock(return_value=True)) as dispatch:
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
    assert resp.status_code == 409
    assert "latest commit" in resp.json()["error"]["message"]
    dispatch.assert_not_awaited()


@pytest.mark.asyncio
async def test_retry_for_superseded_review_returns_409(client, db_session, auth_headers):
    job, review, *_ = await _dead_letter_job(db_session)
    review = await db_session.get(Review, review.id)
    review.status = "superseded"
    await db_session.commit()
    with patch(DISPATCH, AsyncMock(return_value=True)):
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_retry_for_job_without_review_returns_409(client, db_session, auth_headers):
    job, *_ = await _dead_letter_job(db_session)
    job = await reload_job(db_session, job.id)
    job.review_id = None
    await db_session.commit()
    with patch(DISPATCH, AsyncMock(return_value=True)):
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
    assert resp.status_code == 409


# --------------------------------------------------------------------------------------------
# Authorization and tenant isolation
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_viewer_cannot_retry(client, db_session):
    job, review, *_ = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=True)) as dispatch:
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=_headers("viewer"))
    assert resp.status_code == 403
    dispatch.assert_not_awaited()
    assert len(await _jobs_for(db_session, review.id)) == 1


@pytest.mark.asyncio
async def test_cross_tenant_retry_is_denied_and_creates_nothing(client, db_session):
    job, review, *_ = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=True)) as dispatch:
        resp = await client.post(
            f"/api/v1/reviews/jobs/{job.id}/retry", headers=_headers("admin", organization_id="org-b-id")
        )
    assert resp.status_code in (403, 404)
    dispatch.assert_not_awaited()
    assert len(await _jobs_for(db_session, review.id)) == 1
    assert await _retry_audits(db_session) == []


@pytest.mark.asyncio
async def test_session_without_organization_is_denied(client, db_session):
    job, review, *_ = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=True)):
        resp = await client.post(
            f"/api/v1/reviews/jobs/{job.id}/retry", headers=_headers("admin", organization_id=None)
        )
    assert resp.status_code in (401, 403)
    assert len(await _jobs_for(db_session, review.id)) == 1


@pytest.mark.asyncio
async def test_unknown_job_returns_404(client, auth_headers):
    resp = await client.post("/api/v1/reviews/jobs/does-not-exist/retry", headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_unauthenticated_retry_is_rejected(client, db_session):
    job, *_ = await _dead_letter_job(db_session)
    resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry")
    assert resp.status_code == 401


# --------------------------------------------------------------------------------------------
# GitHub idempotency
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retried_job_never_reposts_published_review(client, db_session, auth_headers):
    """A job that published its review but then dead-lettered must not post it again on retry."""
    job, review, *_ = await make_job(db_session, org_id=ORG)
    with GitHubMocks() as gh, patch(
        "app.services.github_review_publisher.ReviewPipeline.run", AsyncMock(return_value=engine_result())
    ):
        first = await client.post(f"/api/v1/reviews/jobs/{job.id}/execute", headers=auth_headers)
        assert first.status_code == 200 and gh.create_review.await_count == 1

        # Simulate a failure after publishing (e.g. the final check-run update kept failing).
        published = (
            await db_session.execute(
                select(ReviewPublication).where(ReviewPublication.review_id == review.id)
            )
        ).scalars().all()
        assert any(p.kind == "review" and p.state == "published" for p in published)
        old = await reload_job(db_session, job.id)
        old.status = "dead_letter"
        rev = await db_session.get(Review, review.id)
        rev.status = "failed"
        await db_session.commit()

        with patch(DISPATCH, AsyncMock(return_value=True)):
            retry = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
        assert retry.status_code == 202
        run = await client.post(f"/api/v1/reviews/jobs/{retry.json()['job_id']}/execute", headers=auth_headers)

    assert run.status_code == 200 and run.json()["status"] == "completed"
    assert gh.create_review.await_count == 1  # the published review was reused, not re-posted


# --------------------------------------------------------------------------------------------
# Audit
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_successful_retry_is_audit_logged(client, db_session, auth_headers):
    job, review, repo, pr = await _dead_letter_job(db_session)
    with patch(DISPATCH, AsyncMock(return_value=True)):
        resp = await client.post(
            f"/api/v1/reviews/jobs/{job.id}/retry", headers={**auth_headers, "User-Agent": "pytest-agent"}
        )
    new_job_id = resp.json()["job_id"]

    audits = await _retry_audits(db_session)
    assert len(audits) == 1
    entry = audits[0]
    assert entry.resource_type == "review_job" and entry.resource_id == new_job_id
    assert entry.organization_id == repo.organization_id == ORG
    assert entry.user_id == "test-admin-user-id"
    assert entry.user_agent == "pytest-agent"
    details = json.loads(entry.details)
    assert details["previous_job_id"] == job.id
    assert details["previous_status"] == "dead_letter"
    assert details["previous_error_code"] == "timeout"
    assert details["previous_attempt_count"] == 1
    assert details["review_id"] == review.id
    assert details["pull_request_id"] == pr.id
    assert details["repository_id"] == repo.id
    assert details["dispatched"] is True


@pytest.mark.asyncio
async def test_rejected_retry_is_not_audit_logged(client, db_session, auth_headers):
    job, *_ = await make_job(db_session, org_id=ORG)  # still queued
    with patch(DISPATCH, AsyncMock(return_value=True)):
        resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)
    assert resp.status_code == 409
    assert await _retry_audits(db_session) == []


# --------------------------------------------------------------------------------------------
# latest_job on reviews
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_review_read_exposes_latest_job(client, db_session, auth_headers):
    job, review, *_ = await _dead_letter_job(db_session)
    body = (await client.get(f"/api/v1/reviews/{review.id}", headers=auth_headers)).json()
    assert body["latest_job"]["id"] == job.id
    assert body["latest_job"]["status"] == "dead_letter"
    assert "Retry the job" in body["latest_job"]["status_detail"]

    with patch(DISPATCH, AsyncMock(return_value=True)):
        new_id = (await client.post(f"/api/v1/reviews/jobs/{job.id}/retry", headers=auth_headers)).json()["job_id"]
    body = (await client.get(f"/api/v1/reviews/{review.id}", headers=auth_headers)).json()
    assert body["latest_job"]["id"] == new_id and body["latest_job"]["status"] == "queued"


def test_review_read_without_jobs_has_no_latest_job():
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    data = {
        "id": "r", "pull_request_id": "p", "repository_id": "repo", "commit_sha": "s", "status": "pending",
        "total_findings": 0, "critical_findings": 0, "high_findings": 0, "created_at": now, "updated_at": now,
    }
    assert ReviewRead.model_validate(data).latest_job is None
