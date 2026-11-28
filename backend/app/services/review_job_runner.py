"""Durable review job state machine (Issue #113).

All job state transitions are compare-and-set UPDATEs so that duplicate task
delivery, concurrent workers, worker crashes, and the stale-job sweeper can never
corrupt each other. State machine::

    queued ──claim──▶ processing ──complete──▶ completed
       ▲                  │ │
       │   retryable      │ └─ non-retryable ─▶ failed
       └──────────────────┤
                          └─ attempts exhausted ─▶ dead_letter

A ``processing`` job whose lease has expired (worker died) is returned to
``queued`` (or ``dead_letter`` when attempts are exhausted) by ``recover_stale_jobs``.

While a job runs, ``LeaseKeeper`` renews its short lease from a background task (Issue #183), so a dead
worker's job is recovered within about one lease plus one sweep instead of after the whole time limit.
"""

import asyncio
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm.util import identity_key

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.models.review import Review
from app.models.review_job import ReviewJob

# A queued job that was never handed to the broker is re-dispatched after this grace period,
# which avoids racing the original dispatch that happens right after the creating transaction commits.
UNDISPATCHED_GRACE_SECONDS = 15

ACTIVE_STATUSES = ("queued", "processing")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def _refresh_loaded_job(session: AsyncSession, job_id: str) -> None:
    """Bulk UPDATEs bypass the ORM; refresh a ReviewJob already loaded in this session so it is not stale."""
    loaded = session.identity_map.get(identity_key(ReviewJob, job_id))
    if loaded is not None:
        await session.refresh(loaded)


@dataclass(frozen=True)
class FailureInfo:
    """Sanitized failure description. ``message`` never contains raw exception text."""

    code: str
    retryable: bool
    message: str


_MESSAGES = {
    "timeout": "The review exceeded its time limit.",
    "upstream_error": "A dependency (GitHub or AI provider) was temporarily unavailable.",
    "publish_failed": "Publishing review results to GitHub failed.",
    "lease_expired": "The worker processing this review stopped responding.",
    "not_found": "A resource required by this review no longer exists.",
    "invalid_job": "The review job is invalid and cannot be processed.",
    "internal_error": "An internal error occurred while processing the review.",
    "superseded": "A newer commit was pushed; this review was superseded.",
}


class PublishError(Exception):
    """Raised when publishing to GitHub failed; retried because publication is idempotent."""


def failure_for_code(code: str, *, retryable: bool = True) -> FailureInfo:
    return FailureInfo(code=code, retryable=retryable, message=_MESSAGES.get(code, _MESSAGES["internal_error"]))


def classify_failure(exc: BaseException) -> FailureInfo:
    """Map an exception to a sanitized, actionable failure. Never echoes ``str(exc)``."""
    name = type(exc).__name__
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)) or name == "SoftTimeLimitExceeded":
        return failure_for_code("timeout")
    if isinstance(exc, PublishError):
        return failure_for_code("publish_failed")
    if isinstance(exc, (httpx.TransportError, httpx.TimeoutException)):
        return failure_for_code("upstream_error")
    if isinstance(exc, RevoraException):
        if exc.status_code == 404:
            return failure_for_code("not_found", retryable=False)
        if exc.status_code == 429 or exc.status_code >= 500:
            return failure_for_code("upstream_error")
        return failure_for_code("invalid_job", retryable=False)
    return failure_for_code("internal_error")


def compute_backoff_seconds(attempt: int) -> float:
    """Exponential backoff (base * 2^(attempt-1)) capped at the max, plus up to 10% jitter."""
    exp = max(attempt - 1, 0)
    delay = min(settings.REVIEW_JOB_RETRY_MAX_SECONDS, settings.REVIEW_JOB_RETRY_BASE_SECONDS * (2**exp))
    return delay + random.uniform(0, delay * 0.1)  # noqa: S311 - retry jitter, not security-sensitive


def status_detail(job: ReviewJob, now: Optional[datetime] = None) -> str:
    """Human readable, secret-free description of where a job is."""
    now = now or utcnow()
    attempts = f"attempt {job.attempt_count}/{job.max_attempts}"
    if job.status == "queued":
        if job.next_retry_at is not None:
            retry_at = job.next_retry_at if job.next_retry_at.tzinfo else job.next_retry_at.replace(tzinfo=timezone.utc)
            wait = int((retry_at - now).total_seconds())
            reason = _MESSAGES.get(job.error_code or "", "")
            if wait > 0:
                return f"Retrying in {wait}s ({attempts}). Last error: {reason}".strip()
            return f"Retry due ({attempts}). Last error: {reason}".strip()
        return "Queued, waiting for a worker."
    if job.status == "processing":
        return f"Processing ({attempts})."
    if job.status == "completed":
        return "Completed."
    if job.status == "dead_letter":
        return f"Dead-lettered after {job.attempt_count} attempts: {_MESSAGES.get(job.error_code or '', 'unknown error')} Retry the job to run it again."
    if job.status == "cancelled":
        return f"Cancelled: {_MESSAGES.get(job.error_code or '', 'no reason recorded')}"
    if job.status == "failed":
        return f"Failed: {_MESSAGES.get(job.error_code or '', 'unknown error')}"
    return job.status.capitalize() + "."


async def claim(
    session: AsyncSession,
    job_id: str,
    worker_id: str,
    *,
    ignore_backoff: bool = False,
) -> bool:
    """Atomically claim a job for ``worker_id``. Returns False if it is not claimable.

    Claimable: queued (retry due) or processing with an expired lease, with attempts remaining.
    Exactly one concurrent caller can win.
    """
    now = utcnow()
    lease = timedelta(seconds=settings.REVIEW_JOB_LEASE_SECONDS)
    retry_due = True if ignore_backoff else or_(ReviewJob.next_retry_at.is_(None), ReviewJob.next_retry_at <= now)
    claimable = or_(
        and_(ReviewJob.status == "queued", retry_due),
        and_(ReviewJob.status == "processing", ReviewJob.lease_expires_at < now),
        # Jobs written by pre-lease versions have no lease; treat as stale after one lease period.
        and_(
            ReviewJob.status == "processing",
            ReviewJob.lease_expires_at.is_(None),
            ReviewJob.updated_at < now - lease,
        ),
    )
    stmt = (
        update(ReviewJob)
        .where(ReviewJob.id == job_id, ReviewJob.attempt_count < ReviewJob.max_attempts, claimable)
        .values(
            status="processing",
            attempt_count=ReviewJob.attempt_count + 1,
            locked_by=worker_id,
            lease_expires_at=now + lease,
            heartbeat_at=now,
            started_at=now,
            next_retry_at=None,
            completed_at=None,
        )
        .execution_options(synchronize_session=False)
    )
    result = await session.execute(stmt)
    await session.commit()
    await _refresh_loaded_job(session, job_id)
    return result.rowcount == 1


async def heartbeat(session: AsyncSession, job_id: str, worker_id: str, *, now: Optional[datetime] = None) -> bool:
    """Extend the lease. Returns False if this worker no longer owns the job."""
    now = now or utcnow()
    stmt = (
        update(ReviewJob)
        .where(ReviewJob.id == job_id, ReviewJob.locked_by == worker_id, ReviewJob.status == "processing")
        .values(heartbeat_at=now, lease_expires_at=now + timedelta(seconds=settings.REVIEW_JOB_LEASE_SECONDS))
        .execution_options(synchronize_session=False)
    )
    result = await session.execute(stmt)
    await session.commit()
    return result.rowcount == 1


async def complete(session: AsyncSession, job_id: str, worker_id: str) -> bool:
    """Mark the job completed iff this worker still owns it."""
    now = utcnow()
    stmt = (
        update(ReviewJob)
        .where(ReviewJob.id == job_id, ReviewJob.locked_by == worker_id, ReviewJob.status == "processing")
        .values(
            status="completed",
            completed_at=now,
            locked_by=None,
            lease_expires_at=None,
            next_retry_at=None,
            error_code=None,
        )
        .execution_options(synchronize_session=False)
    )
    result = await session.execute(stmt)
    await session.commit()
    await _refresh_loaded_job(session, job_id)
    return result.rowcount == 1


async def cancel(session: AsyncSession, job_id: str, worker_id: str, code: str = "superseded") -> bool:
    """Mark a processing job cancelled (terminal, not retried) iff this worker still owns it."""
    now = utcnow()
    stmt = (
        update(ReviewJob)
        .where(ReviewJob.id == job_id, ReviewJob.locked_by == worker_id, ReviewJob.status == "processing")
        .values(
            status="cancelled",
            completed_at=now,
            locked_by=None,
            lease_expires_at=None,
            next_retry_at=None,
            error_code=code,
            error_message=_MESSAGES.get(code, _MESSAGES["internal_error"]),
        )
        .execution_options(synchronize_session=False)
    )
    result = await session.execute(stmt)
    await session.commit()
    await _refresh_loaded_job(session, job_id)
    return getattr(result, "rowcount", 0) == 1


async def record_failure(
    session: AsyncSession,
    job_id: str,
    worker_id: Optional[str],
    failure: FailureInfo,
    *,
    retry_delay_seconds: Optional[float] = None,
    extra_values: Optional[Dict[str, Any]] = None,
    now: Optional[datetime] = None,
) -> Optional[str]:
    """Move a processing job to queued (retry), failed, or dead_letter.

    Returns the new status, or None when the worker no longer owns the job (lost lease).
    ``worker_id=None`` is used by the stale-job sweeper, which has no ownership.
    ``retry_delay_seconds`` overrides the exponential backoff (0 retries immediately) and ``extra_values``
    are written in the same compare-and-set UPDATE.
    """
    # Discard half-finished work from the failed attempt. Only roll back when needed: a rollback
    # expires every loaded object, which callers sharing this session would otherwise trip over.
    if not session.sync_session.is_active or session.new or session.dirty or session.deleted:
        await session.rollback()
    job = (
        await session.execute(
            select(ReviewJob).where(ReviewJob.id == job_id).execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if job is None or job.status != "processing":
        return None
    if worker_id is not None and job.locked_by != worker_id:
        return None

    now = now or utcnow()
    values: dict = {
        "error_code": failure.code,
        "error_message": failure.message,
        "locked_by": None,
        "lease_expires_at": None,
        **(extra_values or {}),
    }
    if not failure.retryable:
        new_status = "failed"
        values.update(status="failed", completed_at=now, next_retry_at=None)
    elif job.attempt_count >= job.max_attempts:
        new_status = "dead_letter"
        values.update(status="dead_letter", dead_lettered_at=now, completed_at=now, next_retry_at=None)
    else:
        new_status = "queued"
        delay = compute_backoff_seconds(job.attempt_count) if retry_delay_seconds is None else retry_delay_seconds
        values.update(
            status="queued",
            next_retry_at=now + timedelta(seconds=delay),
            celery_task_id=None,  # forces the sweeper / retry dispatcher to enqueue a fresh task
        )

    stmt = (
        update(ReviewJob)
        .where(ReviewJob.id == job_id, ReviewJob.status == "processing", ReviewJob.locked_by == job.locked_by)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    result = await session.execute(stmt)
    if result.rowcount != 1:
        await session.rollback()
        return None

    if job.review_id:
        review_status = "failed" if new_status in ("failed", "dead_letter") else "pending"
        await session.execute(
            update(Review)
            .where(Review.id == job.review_id)
            .values(status=review_status)
            .execution_options(synchronize_session=False)
        )
    await session.commit()
    await _refresh_loaded_job(session, job_id)
    logger.warning(
        "review_job_failure job_id=%s attempt=%s/%s code=%s outcome=%s",
        job_id,
        job.attempt_count,
        job.max_attempts,
        failure.code,
        new_status,
    )
    return new_status


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def recover_stale_jobs(session: AsyncSession, *, now: Optional[datetime] = None) -> Tuple[int, int]:
    """Return expired-lease jobs to the queue (or dead-letter them). Returns (requeued, dead_lettered).

    A dead worker's job is retried immediately (no backoff): the crash was not the job's fault, and
    ``REVIEW_JOB_MAX_ATTEMPTS`` still bounds a job that kills every worker it runs on. The time since the
    worker's last heartbeat is stored on the row as the recovery time (Issue #183).
    """
    now = now or utcnow()
    lease = timedelta(seconds=settings.REVIEW_JOB_LEASE_SECONDS)
    stale_ids = (
        await session.execute(
            select(ReviewJob.id, ReviewJob.locked_by).where(
                ReviewJob.status == "processing",
                or_(
                    ReviewJob.lease_expires_at < now,
                    and_(ReviewJob.lease_expires_at.is_(None), ReviewJob.updated_at < now - lease),
                ),
            )
        )
    ).all()

    requeued = dead_lettered = 0
    for job_id, locked_by in stale_ids:
        # Re-check inside the CAS: a worker may have heartbeated since the SELECT.
        job = (
            await session.execute(
                select(ReviewJob).where(ReviewJob.id == job_id).execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if job is None or job.status != "processing" or job.locked_by != locked_by:
            continue
        if job.lease_expires_at is not None and _aware(job.lease_expires_at) >= now:
            continue
        last_alive = job.heartbeat_at or job.started_at or job.updated_at
        lag = max((now - _aware(last_alive)).total_seconds(), 0.0) if last_alive else None
        # Use the owner recorded on the row, so the CAS in record_failure fails if the worker finished meanwhile.
        outcome = await record_failure(
            session,
            job_id,
            locked_by,
            failure_for_code("lease_expired"),
            retry_delay_seconds=0,
            extra_values={"last_lease_recovered_at": now, "last_lease_recovery_seconds": lag},
            now=now,
        )
        if outcome is not None:
            logger.warning(
                "review_job_lease_recovered job_id=%s outcome=%s seconds_since_heartbeat=%s",
                job_id,
                outcome,
                f"{lag:.1f}" if lag is not None else "unknown",
            )
        if outcome == "queued":
            requeued += 1
        elif outcome == "dead_letter":
            dead_lettered += 1
    return requeued, dead_lettered


async def find_dispatchable_jobs(session: AsyncSession, limit: int = 100) -> List[Tuple[str, str, str]]:
    """Queued jobs that are due but have no live task: (job_id, repository_id, pull_request_id).

    A job just taken back from a dead worker skips the undispatched grace period: the grace only avoids racing
    the dispatch that follows job creation, and no such dispatch exists for a recovered job.
    """
    now = utcnow()
    redispatch_cutoff = now - timedelta(seconds=settings.REVIEW_JOB_REDISPATCH_AFTER_SECONDS)
    grace_cutoff = now - timedelta(seconds=UNDISPATCHED_GRACE_SECONDS)
    stmt = (
        select(ReviewJob.id, ReviewJob.repository_id, ReviewJob.pull_request_id)
        .where(
            ReviewJob.status == "queued",
            ReviewJob.attempt_count < ReviewJob.max_attempts,
            or_(ReviewJob.next_retry_at.is_(None), ReviewJob.next_retry_at <= now),
            or_(
                and_(
                    ReviewJob.celery_task_id.is_(None),
                    or_(ReviewJob.updated_at < grace_cutoff, ReviewJob.error_code == "lease_expired"),
                ),
                func.coalesce(ReviewJob.queued_at, ReviewJob.created_at) < redispatch_cutoff,
            ),
        )
        .order_by(ReviewJob.created_at)
        .limit(limit)
    )
    return [tuple(row) for row in (await session.execute(stmt)).all()]


def uncancel_current_task() -> None:
    """Clear a cancellation this code requested itself (by ``LeaseKeeper``) once it has been handled."""
    task = asyncio.current_task()
    if task is not None:
        task.uncancel()


def _is_soft_time_limit(exc: BaseException) -> bool:
    # Matched by name so this module does not import Celery (the inline API path runs without it).
    return type(exc).__name__ == "SoftTimeLimitExceeded"


class LeaseKeeper:
    """Renew a claimed job's lease in the background while the job runs (Issue #183).

    Use as ``async with LeaseKeeper(...) as lease:`` around everything after a successful ``claim``. Every
    ``interval`` seconds it extends the lease in its **own** short-lived session (an ``AsyncSession`` must not
    be shared between concurrent tasks). When the worker process dies, the renewals stop and the sweeper
    recovers the job once the lease runs out.

    * A transient database error or a slow renewal is logged and retried on the next tick. The lease
      tolerates two missed renewals (``LEASE >= 3 x HEARTBEAT``).
    * If the job is no longer ours (another worker took it over), ``lost`` is set and the owning task is
      cancelled, so this worker stops spending AI calls on a job it no longer owns.
    * Celery's ``SoftTimeLimitExceeded`` is raised in whichever coroutine is running when the signal arrives.
      If that is this one, it is stored in ``timeout_exc`` and the owning task is cancelled, so the timeout
      is still recorded as a job failure.
    * Renewal stops ``max_renew_seconds`` after the claim (default: the hard time limit). This bounds the
      inline and local paths, which have no Celery hard limit to kill a stuck job.

    Call ``await stop()`` before a terminal transition (complete / cancel / record_failure). Otherwise a
    renewal racing the transition would see the job's own completion as a lost lease.
    """

    def __init__(
        self,
        job_id: str,
        worker_id: str,
        *,
        session_factory: async_sessionmaker,
        interval: Optional[float] = None,
        max_renew_seconds: Optional[float] = None,
        sleep: Callable[[float], Any] = asyncio.sleep,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.job_id = job_id
        self.worker_id = worker_id
        self.lost = False
        self.timeout_exc: Optional[BaseException] = None
        self.renewals = 0
        self._session_factory = session_factory
        self._interval = float(interval if interval is not None else settings.REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS)
        self._max_renew = float(
            max_renew_seconds if max_renew_seconds is not None else settings.REVIEW_JOB_HARD_TIME_LIMIT_SECONDS
        )
        self._sleep = sleep
        self._clock = clock
        self._owner: Optional[asyncio.Task] = None
        self._task: Optional[asyncio.Task] = None
        self._started: datetime = clock()

    @property
    def timed_out(self) -> bool:
        return self.timeout_exc is not None

    async def __aenter__(self) -> "LeaseKeeper":
        self._owner = asyncio.current_task()
        self._started = self._clock()
        self._task = asyncio.create_task(self._run(), name=f"review-job-lease-{self.job_id}")
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        await self.stop()

    async def stop(self) -> None:
        """Stop renewing. Idempotent. A cancellation of the caller itself still propagates."""
        task, self._task = self._task, None
        if task is None or task.done():
            return
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    def _cancel_owner(self) -> None:
        if self._owner is not None and not self._owner.done():
            self._owner.cancel()

    async def _renew(self) -> bool:
        async with self._session_factory() as session:
            return await heartbeat(session, self.job_id, self.worker_id, now=self._clock())

    async def _run(self) -> None:
        loop = asyncio.get_running_loop()
        try:
            while True:
                due = loop.time() + self._interval
                await self._sleep(self._interval)
                late = loop.time() - due
                if late > self._interval:
                    # The event loop was blocked; enough of these and the lease would expire under a live job.
                    logger.warning("review_job_heartbeat_late job_id=%s late_seconds=%.1f", self.job_id, late)
                elapsed = (self._clock() - self._started).total_seconds()
                if elapsed >= self._max_renew:
                    logger.warning(
                        "review_job_heartbeat_window_exhausted job_id=%s elapsed_seconds=%.0f", self.job_id, elapsed
                    )
                    return
                try:
                    owned = await asyncio.wait_for(self._renew(), timeout=self._interval)
                except Exception as exc:
                    if _is_soft_time_limit(exc):
                        raise
                    logger.warning(
                        "review_job_heartbeat_error job_id=%s error_type=%s", self.job_id, type(exc).__name__
                    )
                    continue
                if not owned:
                    self.lost = True
                    logger.warning("review_job_lease_lost job_id=%s detected_by=heartbeat", self.job_id)
                    self._cancel_owner()
                    return
                self.renewals += 1
        except Exception as exc:
            if not _is_soft_time_limit(exc):
                # Renewal has stopped; the sweeper will recover the job when the lease runs out.
                logger.error("review_job_heartbeat_crashed job_id=%s error_type=%s", self.job_id, type(exc).__name__)
                raise
            self.timeout_exc = exc
            self._cancel_owner()
