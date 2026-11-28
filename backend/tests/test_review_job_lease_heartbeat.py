"""Short review-job lease kept alive by a background heartbeat (Issue #183).

Covers: renewal keeps a healthy long job from being reclaimed, stop-on-completion, loss of lease, transient
renewal errors, the soft time limit landing in the heartbeat, the renewal window, worker-kill recovery
(requeued and re-dispatched immediately, with time-to-recovery recorded), config validation, metrics and
migration 0011. Time is injected: a manual ticker replaces ``asyncio.sleep`` and a mutable clock replaces
``utcnow``, so nothing sleeps for real except the publisher tests, which use a 50 ms interval.
"""

import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from sqlalchemy import event, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, settings
from app.models.base import Base
from app.models.review_job import ReviewJob
from app.services import review_job_runner as runner
from tests.test_durable_review_jobs import _SECURE, GitHubMocks, engine_result, make_job, reload_job

LEASE = settings.REVIEW_JOB_LEASE_SECONDS
INTERVAL = settings.REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS


class SoftTimeLimitExceeded(Exception):
    """Stand-in for celery.exceptions.SoftTimeLimitExceeded (matched by name)."""


def aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class Clock:
    """Injected clock. Starts in the past so fake timestamps never look 'in the future' to real-time queries."""

    def __init__(self) -> None:
        self.now = runner.utcnow() - timedelta(hours=1)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


class Ticker:
    """Injected ``sleep``: the keeper parks in it until the test releases exactly one tick."""

    def __init__(self) -> None:
        self._parked: asyncio.Queue = asyncio.Queue()
        self._release: asyncio.Queue = asyncio.Queue()

    async def sleep(self, _seconds: float) -> None:
        self._parked.put_nowait(None)
        await self._release.get()

    async def tick(self, keeper: runner.LeaseKeeper) -> None:
        """Run one renewal and wait until the keeper parks again or finishes."""
        await asyncio.wait_for(self._parked.get(), timeout=5)
        self._release.put_nowait(None)
        parked = asyncio.ensure_future(self._parked.get())
        await asyncio.wait({parked, keeper._task}, timeout=5, return_when=asyncio.FIRST_COMPLETED)
        if parked.done():
            self._parked.put_nowait(None)  # keep it for the next tick
        else:
            parked.cancel()


@pytest_asyncio.fixture
async def lease_db(tmp_path):
    """A file database in WAL mode, so the lease keeper's own sessions see the same data as the test's session.

    (The shared in-memory test database gives every new connection an empty database.)
    """
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'lease.db').as_posix()}")

    @event.listens_for(engine.sync_engine, "connect")
    def _wal(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    async with factory() as session:
        session.info["factory"] = factory
        yield session
    await engine.dispose()


def keeper_for(session, job_id: str, worker_id: str, clock: Clock, ticker: Ticker, **kwargs) -> runner.LeaseKeeper:
    kwargs.setdefault("session_factory", session.info["factory"])
    return runner.LeaseKeeper(job_id, worker_id, clock=clock, sleep=ticker.sleep, **kwargs)


async def claimed_job(db_session, worker_id="w-1", **job_kwargs):
    job, *_ = await make_job(db_session, **job_kwargs)
    assert await runner.claim(db_session, job.id, worker_id)
    return job


# --------------------------------------------------------------------------------------------
# LeaseKeeper
# --------------------------------------------------------------------------------------------


async def test_heartbeat_keeps_a_healthy_long_job_from_being_reclaimed(lease_db):
    db_session = lease_db
    job = await claimed_job(db_session)
    clock, ticker = Clock(), Ticker()
    async with keeper_for(db_session, job.id, "w-1", clock, ticker) as keeper:
        for _ in range(15):  # 300s: five times the lease
            clock.advance(INTERVAL)
            await ticker.tick(keeper)
            # The sweeper runs at the same instant and must not touch the live job.
            assert await runner.recover_stale_jobs(db_session, now=clock.now) == (0, 0)
        fresh = await reload_job(db_session, job.id)
        assert fresh.status == "processing" and fresh.locked_by == "w-1"
        assert aware(fresh.lease_expires_at) == clock.now + timedelta(seconds=LEASE)
        assert aware(fresh.heartbeat_at) == clock.now
    assert keeper.renewals == 15 and not keeper.lost


async def test_stop_ends_renewal_so_completion_is_not_seen_as_lost(lease_db):
    db_session = lease_db
    job = await claimed_job(db_session)
    clock, ticker = Clock(), Ticker()
    async with keeper_for(db_session, job.id, "w-1", clock, ticker) as keeper:
        clock.advance(INTERVAL)
        await ticker.tick(keeper)
        task = keeper._task
        await keeper.stop()
        assert task.done()
        assert await runner.complete(db_session, job.id, "w-1")
        await keeper.stop()  # idempotent
    assert keeper.renewals == 1 and not keeper.lost
    assert (await reload_job(db_session, job.id)).status == "completed"


async def test_lost_lease_cancels_the_owner_and_leaves_the_new_owner_alone(lease_db):
    db_session = lease_db
    job = await claimed_job(db_session)
    clock, ticker = Clock(), Ticker()
    keeper = keeper_for(db_session, job.id, "w-1", clock, ticker)
    entered = asyncio.Event()

    async def owner():
        async with keeper:
            entered.set()
            await asyncio.Event().wait()  # a long pipeline stage

    owner_task = asyncio.create_task(owner())
    await entered.wait()
    # Another worker took the job over (for example after the sweeper requeued it).
    await db_session.execute(update(ReviewJob).where(ReviewJob.id == job.id).values(locked_by="w-2"))
    await db_session.commit()

    clock.advance(INTERVAL)
    await ticker.tick(keeper)
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(owner_task, timeout=5)
    assert keeper.lost is True
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "processing" and fresh.locked_by == "w-2"


async def test_transient_renewal_error_is_logged_and_retried(lease_db, caplog):
    db_session = lease_db
    job = await claimed_job(db_session)
    clock, ticker = Clock(), Ticker()
    calls = {"n": 0}

    def flaky_factory():
        calls["n"] += 1
        if calls["n"] == 1:
            raise ConnectionError("db blip ghs_SECRET")
        return db_session.info["factory"]()

    caplog.set_level(logging.WARNING)
    async with keeper_for(db_session, job.id, "w-1", clock, ticker, session_factory=flaky_factory) as keeper:
        clock.advance(INTERVAL)
        await ticker.tick(keeper)
        assert keeper.renewals == 0 and not keeper.lost
        clock.advance(INTERVAL)
        await ticker.tick(keeper)
    assert keeper.renewals == 1 and not keeper.lost
    assert "review_job_heartbeat_error" in caplog.text and "ConnectionError" in caplog.text
    assert "ghs_SECRET" not in caplog.text


async def test_soft_time_limit_in_heartbeat_cancels_owner_and_is_kept(lease_db):
    db_session = lease_db
    job = await claimed_job(db_session)
    clock, ticker = Clock(), Ticker()

    def timing_out_factory():
        raise SoftTimeLimitExceeded()

    keeper = keeper_for(db_session, job.id, "w-1", clock, ticker, session_factory=timing_out_factory)
    entered = asyncio.Event()

    async def owner():
        async with keeper:
            entered.set()
            await asyncio.Event().wait()

    owner_task = asyncio.create_task(owner())
    await entered.wait()
    clock.advance(INTERVAL)
    await ticker.tick(keeper)
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(owner_task, timeout=5)
    assert keeper.timed_out and isinstance(keeper.timeout_exc, SoftTimeLimitExceeded)
    assert not keeper.lost


async def test_renewal_stops_after_the_window_so_a_stuck_inline_job_is_recovered(lease_db):
    db_session = lease_db
    job = await claimed_job(db_session)
    clock, ticker = Clock(), Ticker()
    async with keeper_for(db_session, job.id, "w-1", clock, ticker, max_renew_seconds=2 * INTERVAL) as keeper:
        clock.advance(INTERVAL)
        await ticker.tick(keeper)  # elapsed 1 interval: renewed
        clock.advance(INTERVAL)
        await ticker.tick(keeper)  # elapsed 2 intervals: window exhausted
        assert keeper._task.done()
    assert keeper.renewals == 1 and not keeper.lost
    # Without renewals, the job becomes recoverable one lease after the last heartbeat.
    assert await runner.recover_stale_jobs(db_session, now=clock.now - timedelta(seconds=INTERVAL) + timedelta(seconds=LEASE + 1)) == (1, 0)


# --------------------------------------------------------------------------------------------
# Worker kill: recovery time, immediate requeue and re-dispatch
# --------------------------------------------------------------------------------------------


async def test_killed_worker_job_is_requeued_one_lease_after_last_heartbeat_and_redispatched(lease_db):
    db_session = lease_db
    job = await claimed_job(db_session)
    clock, ticker = Clock(), Ticker()
    keeper = keeper_for(db_session, job.id, "w-1", clock, ticker)
    await keeper.__aenter__()
    clock.advance(INTERVAL)
    await ticker.tick(keeper)
    last_heartbeat = clock.now
    # The worker process dies: the heartbeat simply stops (no stop(), no complete(), no record_failure()).
    keeper._task.cancel()
    await asyncio.gather(keeper._task, return_exceptions=True)

    # Still inside the lease: a slow-but-alive worker would not be robbed.
    assert await runner.recover_stale_jobs(db_session, now=last_heartbeat + timedelta(seconds=LEASE - 1)) == (0, 0)

    recovered_at = last_heartbeat + timedelta(seconds=LEASE + 1)
    assert await runner.recover_stale_jobs(db_session, now=recovered_at) == (1, 0)
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "queued" and fresh.error_code == "lease_expired" and fresh.locked_by is None
    assert aware(fresh.next_retry_at) == recovered_at  # no backoff for a dead worker
    assert aware(fresh.last_lease_recovered_at) == recovered_at
    assert fresh.last_lease_recovery_seconds == pytest.approx(LEASE + 1)
    assert fresh.last_lease_recovery_seconds <= LEASE + settings.REVIEW_JOB_SWEEP_INTERVAL_SECONDS

    # Re-dispatched in the same sweep: the undispatched grace period does not apply to a recovered job.
    assert job.id in [row[0] for row in await runner.find_dispatchable_jobs(db_session)]
    # And any worker can claim it straight away.
    assert await runner.claim(db_session, job.id, "w-2")


_DOOMED_WORKER = """
import asyncio, sys
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.services import review_job_runner as runner

async def main(url, job_id):
    factory = async_sessionmaker(bind=create_async_engine(url), class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        assert await runner.claim(session, job_id, "doomed-worker")
    async with runner.LeaseKeeper(job_id, "doomed-worker", session_factory=factory) as keeper:
        while keeper.renewals < 2:
            await asyncio.sleep(0.05)
        print("heartbeating", flush=True)
        await asyncio.Event().wait()  # a long review stage, until the process is killed

asyncio.run(main(sys.argv[1], sys.argv[2]))
"""


async def test_real_worker_process_killed_mid_job_is_recovered_within_lease_plus_sweep(lease_db, tmp_path):
    """Kill an OS process that holds a heartbeating lease (SIGKILL / TerminateProcess, like the OOM killer)."""
    import os
    import subprocess
    import sys
    import time

    db_session = lease_db
    job, *_ = await make_job(db_session)
    job_id = job.id
    lease, sweep = 3, 1
    env = {
        **os.environ,
        "REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS": "1",
        "REVIEW_JOB_LEASE_SECONDS": str(lease),
        "REVIEW_JOB_SWEEP_INTERVAL_SECONDS": str(sweep),
    }
    url = f"sqlite+aiosqlite:///{(tmp_path / 'lease.db').as_posix()}"
    proc = subprocess.Popen(  # noqa: S603 - fixed argv, test-only
        [sys.executable, "-c", _DOOMED_WORKER, url, job_id],
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        line = await asyncio.wait_for(asyncio.to_thread(proc.stdout.readline), timeout=30)
        assert line.strip() == "heartbeating"
    finally:
        proc.kill()
        proc.wait(timeout=10)
    killed_at = time.monotonic()

    # The sweeper, every `sweep` seconds, as beat would run it.
    requeued_after = None
    while time.monotonic() - killed_at < lease + sweep + 10:
        if await runner.recover_stale_jobs(db_session) == (1, 0):
            requeued_after = time.monotonic() - killed_at
            break
        await asyncio.sleep(sweep)
    assert requeued_after is not None, "job was never recovered"
    fresh = await reload_job(db_session, job_id)
    print(  # evidence when run with -s
        f"recovery: requeued {requeued_after:.2f}s after kill, "
        f"{fresh.last_lease_recovery_seconds:.2f}s after last heartbeat (lease={lease}s, sweep={sweep}s)"
    )
    assert fresh.status == "queued" and fresh.error_code == "lease_expired" and fresh.attempt_count == 1
    # Within one lease + one sweep of the last heartbeat (1s scheduling slack for a loaded CI machine).
    assert requeued_after <= lease + sweep + 1
    assert fresh.last_lease_recovery_seconds <= lease + sweep + 1
    assert job_id in [row[0] for row in await runner.find_dispatchable_jobs(db_session)]


async def test_freshly_created_undispatched_job_still_waits_for_the_grace_period(lease_db):
    db_session = lease_db
    job, *_ = await make_job(db_session)
    assert job.id not in [row[0] for row in await runner.find_dispatchable_jobs(db_session)]


async def test_dead_lettered_recovery_also_records_recovery_time(lease_db):
    db_session = lease_db
    job = await claimed_job(db_session, max_attempts=1)
    now = runner.utcnow() + timedelta(seconds=LEASE + 5)
    assert await runner.recover_stale_jobs(db_session, now=now) == (0, 1)
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "dead_letter" and fresh.last_lease_recovery_seconds is not None


# --------------------------------------------------------------------------------------------
# Publisher integration (real asyncio timing, 50 ms heartbeat)
# --------------------------------------------------------------------------------------------


def fast_heartbeat():
    return patch.object(settings, "REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS", 0.05)


async def test_publisher_keeps_lease_alive_through_a_long_stage_and_completes(lease_db):
    db_session = lease_db
    from app.services.github_review_publisher import GitHubReviewPublisher

    job, *_ = await make_job(db_session)
    pub = GitHubReviewPublisher(db_session)
    seen = {}

    async def slow_pipeline(**_kwargs):
        await asyncio.sleep(0.3)  # six heartbeats
        async with db_session.info["factory"]() as s:
            seen["heartbeat_at"] = (await reload_job(s, job.id)).heartbeat_at
        return engine_result()

    pub.pipeline.run = AsyncMock(side_effect=slow_pipeline)
    with GitHubMocks(), fast_heartbeat():
        result = await pub.execute_review_job(job.id, worker_id="w-1")
    assert result["status"] == "completed"
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "completed"
    assert aware(seen["heartbeat_at"]) > aware(fresh.started_at)  # renewed during the stage


async def test_publisher_stops_and_reports_lease_lost_when_another_worker_takes_over(lease_db):
    db_session = lease_db
    from app.services.github_review_publisher import GitHubReviewPublisher

    job, *_ = await make_job(db_session)
    job_id = job.id  # the publisher's rollback expires loaded objects
    pub = GitHubReviewPublisher(db_session)

    async def stolen_pipeline(**_kwargs):
        async with db_session.info["factory"]() as s:
            await s.execute(update(ReviewJob).where(ReviewJob.id == job_id).values(locked_by="w-2"))
            await s.commit()
        await asyncio.Event().wait()  # would run forever without the lease keeper

    pub.pipeline.run = AsyncMock(side_effect=stolen_pipeline)
    with GitHubMocks() as gh, fast_heartbeat():
        result = await asyncio.wait_for(pub.execute_review_job(job_id, worker_id="w-1"), timeout=5)
    assert result == {"status": "lease_lost", "job_id": job_id}
    assert gh.create_review.await_count == 0
    fresh = await reload_job(db_session, job_id)
    assert fresh.status == "processing" and fresh.locked_by == "w-2"  # the new owner's state is untouched


async def test_publisher_records_timeout_when_soft_limit_lands_in_heartbeat(lease_db):
    db_session = lease_db
    from app.services.github_review_publisher import GitHubReviewPublisher

    job, *_ = await make_job(db_session)
    pub = GitHubReviewPublisher(db_session)

    async def hanging_pipeline(**_kwargs):
        await asyncio.Event().wait()

    pub.pipeline.run = AsyncMock(side_effect=hanging_pipeline)
    with (
        GitHubMocks(),
        fast_heartbeat(),
        patch.object(runner, "heartbeat", AsyncMock(side_effect=SoftTimeLimitExceeded())),
        pytest.raises(SoftTimeLimitExceeded),
    ):
        await asyncio.wait_for(pub.execute_review_job(job.id, worker_id="w-1"), timeout=5)
    fresh = await reload_job(db_session, job.id)
    assert fresh.status == "queued" and fresh.error_code == "timeout" and fresh.locked_by is None


# --------------------------------------------------------------------------------------------
# Configuration, Celery, metrics, migration
# --------------------------------------------------------------------------------------------


def test_defaults_recover_a_dead_worker_in_about_a_minute():
    assert settings.REVIEW_JOB_LEASE_SECONDS >= 3 * settings.REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS
    assert settings.REVIEW_JOB_LEASE_SECONDS + settings.REVIEW_JOB_SWEEP_INTERVAL_SECONDS <= 90


def test_lease_must_cover_three_heartbeats():
    with pytest.raises(ValueError, match="3 x REVIEW_JOB_HEARTBEAT"):
        Settings(REVIEW_JOB_LEASE_SECONDS=50, REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS=20, **_SECURE)
    with pytest.raises(ValueError, match="HEARTBEAT_INTERVAL"):
        Settings(REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS=0, **_SECURE)


def test_sweep_interval_must_not_exceed_lease():
    with pytest.raises(ValueError, match="SWEEP_INTERVAL"):
        Settings(REVIEW_JOB_LEASE_SECONDS=60, REVIEW_JOB_SWEEP_INTERVAL_SECONDS=61, **_SECURE)


def test_previous_long_lease_configuration_is_still_accepted():
    s = Settings(REVIEW_JOB_LEASE_SECONDS=900, REVIEW_JOB_SWEEP_INTERVAL_SECONDS=60, **_SECURE)
    assert s.REVIEW_JOB_LEASE_SECONDS == 900


def test_visibility_timeout_follows_hard_time_limit_not_the_short_lease():
    from app.workers.celery_app import celery_app

    visibility = celery_app.conf.broker_transport_options["visibility_timeout"]
    assert visibility == settings.REVIEW_JOB_HARD_TIME_LIMIT_SECONDS + 300
    assert visibility > settings.REVIEW_JOB_LEASE_SECONDS


async def test_metrics_expose_recovery_time_and_heartbeat_age(client, db_session):
    recovered = await claimed_job(db_session, worker_id="w-1")
    await claimed_job(db_session, worker_id="w-2")  # live job: drives the heartbeat-age gauge
    await db_session.execute(
        update(ReviewJob)
        .where(ReviewJob.id == recovered.id)
        .values(heartbeat_at=runner.utcnow() - timedelta(seconds=70), lease_expires_at=runner.utcnow() - timedelta(seconds=10))
    )
    await db_session.commit()
    assert await runner.recover_stale_jobs(db_session) == (1, 0)

    text = (await client.get("/metrics")).text
    assert "revora_review_job_lease_recoveries_24h 1" in text
    assert 'revora_review_job_lease_recovery_seconds_bucket{le="60"} 0' in text
    assert 'revora_review_job_lease_recovery_seconds_bucket{le="90"} 1' in text
    assert "revora_review_job_lease_recovery_seconds_count 1" in text
    assert "revora_review_job_oldest_heartbeat_age_seconds" in text
    assert recovered.id not in text


def test_migration_0011_adds_and_drops_recovery_columns(tmp_path, monkeypatch):
    from alembic.config import Config

    from alembic import command

    db_file = tmp_path / "mig.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    cfg = Config("alembic.ini")

    def columns():
        with sqlite3.connect(db_file) as conn:
            return {row[1] for row in conn.execute("PRAGMA table_info(review_jobs)")}

    command.upgrade(cfg, "head")
    assert {"last_lease_recovered_at", "last_lease_recovery_seconds"} <= columns()
    command.downgrade(cfg, "0010_ai_observability")
    assert not {"last_lease_recovered_at", "last_lease_recovery_seconds"} & columns()
    command.upgrade(cfg, "head")
    assert {"last_lease_recovered_at", "last_lease_recovery_seconds"} <= columns()
