"""Review queue and processing metrics in Prometheus text format (Issue #113).

Metrics are derived from the ``review_jobs`` table at scrape time rather than from in-process counters.
API and worker run as separate processes (and restart), so process-local counters would be invisible or
reset; the database is the one place that always has the truth. The output contains only aggregate numbers
and fixed labels: no repository names, ids, or error text.
"""

from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.review_job import ReviewJob
from app.services.review_job_runner import utcnow

JOB_STATUSES = ("queued", "processing", "completed", "failed", "dead_letter", "cancelled")
DURATION_BUCKETS = (5, 15, 30, 60, 120, 300, 600, 1800)
RECOVERY_BUCKETS = (15, 30, 60, 90, 120, 300, 900)
DURATION_WINDOW = timedelta(hours=24)
MAX_DURATION_SAMPLES = 5000


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def collect(session: AsyncSession) -> Dict[str, object]:
    now = utcnow()
    counts = dict(
        (await session.execute(select(ReviewJob.status, func.count()).group_by(ReviewJob.status))).all()
    )

    oldest_queued = (
        await session.execute(
            select(func.min(ReviewJob.created_at)).where(
                ReviewJob.status == "queued",
                (ReviewJob.next_retry_at.is_(None)) | (ReviewJob.next_retry_at <= now),
            )
        )
    ).scalar_one_or_none()
    oldest_age = max((now - _aware(oldest_queued)).total_seconds(), 0.0) if oldest_queued else 0.0

    stale_processing = (
        await session.execute(
            select(func.count()).where(ReviewJob.status == "processing", ReviewJob.lease_expires_at < now)
        )
    ).scalar_one()

    oldest_heartbeat = (
        await session.execute(
            select(func.min(ReviewJob.heartbeat_at)).where(
                ReviewJob.status == "processing", ReviewJob.heartbeat_at.is_not(None)
            )
        )
    ).scalar_one_or_none()
    oldest_heartbeat_age = max((now - _aware(oldest_heartbeat)).total_seconds(), 0.0) if oldest_heartbeat else 0.0

    window_start = now - DURATION_WINDOW
    # Time from a dead worker's last heartbeat to its job being requeued (Issue #183). One sample per job:
    # the row keeps only its latest recovery.
    recoveries = [
        float(r)
        for r in (
            await session.execute(
                select(ReviewJob.last_lease_recovery_seconds)
                .where(
                    ReviewJob.last_lease_recovered_at >= window_start,
                    ReviewJob.last_lease_recovery_seconds.is_not(None),
                )
                .limit(MAX_DURATION_SAMPLES)
            )
        ).scalars()
        if r is not None
    ]
    attempts_24h = (
        await session.execute(
            select(func.coalesce(func.sum(ReviewJob.attempt_count), 0)).where(ReviewJob.updated_at >= window_start)
        )
    ).scalar_one()
    retries_24h = (
        await session.execute(
            select(func.coalesce(func.sum(ReviewJob.attempt_count - 1), 0)).where(
                ReviewJob.updated_at >= window_start, ReviewJob.attempt_count > 1
            )
        )
    ).scalar_one()

    rows = (
        await session.execute(
            select(ReviewJob.started_at, ReviewJob.completed_at)
            .where(
                ReviewJob.status == "completed",
                ReviewJob.completed_at >= window_start,
                ReviewJob.started_at.is_not(None),
            )
            .order_by(ReviewJob.completed_at.desc())
            .limit(MAX_DURATION_SAMPLES)
        )
    ).all()
    durations = [max((_aware(c) - _aware(s)).total_seconds(), 0.0) for s, c in rows if s and c]

    return {
        "counts": {status: int(counts.get(status, 0)) for status in JOB_STATUSES},
        "oldest_queued_age": oldest_age,
        "stale_processing": int(stale_processing),
        "oldest_heartbeat_age": oldest_heartbeat_age,
        "lease_recoveries": recoveries,
        "attempts_24h": int(attempts_24h),
        "retries_24h": int(retries_24h),
        "durations": durations,
    }


def render(data: Dict[str, object]) -> str:
    lines: List[str] = []
    counts: Dict[str, int] = data["counts"]  # type: ignore[assignment]
    durations: List[float] = data["durations"]  # type: ignore[assignment]
    recoveries: List[float] = data["lease_recoveries"]  # type: ignore[assignment]

    lines += ["# HELP revora_review_jobs Review jobs by current status.", "# TYPE revora_review_jobs gauge"]
    lines += [f'revora_review_jobs{{status="{s}"}} {counts[s]}' for s in JOB_STATUSES]

    lines += [
        "# HELP revora_review_queue_depth Review jobs waiting for or being processed by a worker.",
        "# TYPE revora_review_queue_depth gauge",
        f"revora_review_queue_depth {counts['queued'] + counts['processing']}",
        "# HELP revora_review_queue_oldest_age_seconds Age of the oldest queued job that is due to run.",
        "# TYPE revora_review_queue_oldest_age_seconds gauge",
        f"revora_review_queue_oldest_age_seconds {data['oldest_queued_age']:.3f}",
        "# HELP revora_review_jobs_stale_processing Processing jobs whose lease expired (worker likely dead).",
        "# TYPE revora_review_jobs_stale_processing gauge",
        f"revora_review_jobs_stale_processing {data['stale_processing']}",
        "# HELP revora_review_job_oldest_heartbeat_age_seconds Seconds since the stalest processing job's last heartbeat.",
        "# TYPE revora_review_job_oldest_heartbeat_age_seconds gauge",
        f"revora_review_job_oldest_heartbeat_age_seconds {data['oldest_heartbeat_age']:.3f}",
        "# HELP revora_review_job_lease_recoveries_24h Jobs recovered from a dead worker in the last 24h.",
        "# TYPE revora_review_job_lease_recoveries_24h gauge",
        f"revora_review_job_lease_recoveries_24h {len(recoveries)}",
        "# HELP revora_review_job_attempts_24h Execution attempts of jobs updated in the last 24h.",
        "# TYPE revora_review_job_attempts_24h gauge",
        f"revora_review_job_attempts_24h {data['attempts_24h']}",
        "# HELP revora_review_job_retries_24h Retry attempts (attempts beyond the first) in the last 24h.",
        "# TYPE revora_review_job_retries_24h gauge",
        f"revora_review_job_retries_24h {data['retries_24h']}",
        "# HELP revora_review_job_duration_seconds Duration of jobs completed in the last 24h.",
        "# TYPE revora_review_job_duration_seconds histogram",
    ]
    for bound in DURATION_BUCKETS:
        lines.append(f'revora_review_job_duration_seconds_bucket{{le="{bound}"}} {sum(1 for d in durations if d <= bound)}')
    lines.append(f'revora_review_job_duration_seconds_bucket{{le="+Inf"}} {len(durations)}')
    lines.append(f"revora_review_job_duration_seconds_sum {sum(durations):.3f}")
    lines.append(f"revora_review_job_duration_seconds_count {len(durations)}")

    lines += [
        "# HELP revora_review_job_lease_recovery_seconds Seconds from a dead worker's last heartbeat to its job "
        "being requeued, for recoveries in the last 24h.",
        "# TYPE revora_review_job_lease_recovery_seconds histogram",
    ]
    for bound in RECOVERY_BUCKETS:
        lines.append(
            f'revora_review_job_lease_recovery_seconds_bucket{{le="{bound}"}} {sum(1 for r in recoveries if r <= bound)}'
        )
    lines.append(f'revora_review_job_lease_recovery_seconds_bucket{{le="+Inf"}} {len(recoveries)}')
    lines.append(f"revora_review_job_lease_recovery_seconds_sum {sum(recoveries):.3f}")
    lines.append(f"revora_review_job_lease_recovery_seconds_count {len(recoveries)}")
    return "\n".join(lines) + "\n"
