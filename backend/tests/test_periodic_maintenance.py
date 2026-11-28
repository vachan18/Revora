"""Periodic maintenance on Celery beat: schedule, settings, and run-twice idempotency (Issues #181, #200)."""

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from celery.schedules import crontab
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.user import User
from app.models.webhook_delivery import WebhookDelivery
from app.services.digest_service import DigestService
from app.services.email.factory import get_default_mock_provider

_SECURE = {"_env_file": None, "SECRET_KEY": secrets.token_urlsafe(48), "ENCRYPTION_KEY": secrets.token_urlsafe(48)}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@pytest.fixture
def mock_provider():
    provider = get_default_mock_provider()
    provider.clear()
    provider.simulate_failure = False
    yield provider
    provider.clear()
    provider.simulate_failure = False


@pytest.fixture
def task_session(db_session: AsyncSession):
    """Route the tasks' AsyncSessionLocal to the test session."""

    class _Ctx:
        async def __aenter__(self):
            return db_session

        async def __aexit__(self, *_exc):
            return None

    with patch("app.core.database.AsyncSessionLocal", side_effect=lambda: _Ctx()):
        yield db_session


@pytest.fixture
async def organization(db_session: AsyncSession) -> Organization:
    org = Organization(id=str(uuid.uuid4()), name="maint-org", slug=f"org-{uuid.uuid4().hex[:8]}")
    db_session.add(org)
    await db_session.commit()
    return org


async def _make_user(
    session: AsyncSession, org: Organization, *, frequency: str = "daily", active: bool = True
) -> User:
    user = User(
        id=str(uuid.uuid4()),
        email=f"dev-{uuid.uuid4().hex[:8]}@example.com",
        hashed_password="x",
        full_name="Dev",
        organization_id=org.id,
        is_active=active,
    )
    session.add(user)
    session.add(
        NotificationPreference(
            user_id=user.id,
            email_notifications_enabled=True,
            email_daily_digest=True,
            digest_frequency=frequency,
        )
    )
    await session.commit()
    return user


# ── Beat schedule ──


EXPECTED_ENTRIES = {
    "recover-stale-review-jobs": "app.workers.tasks.recover_stale_review_jobs_task",
    "prune-expired-webhook-deliveries": "app.workers.tasks.prune_expired_webhook_deliveries_task",
    "prune-expired-notifications": "app.workers.tasks.prune_expired_notifications_task",
    "dispatch-daily-review-digests": "app.workers.tasks.dispatch_daily_review_digests_task",
    "dispatch-weekly-review-digests": "app.workers.tasks.dispatch_weekly_review_digests_task",
}


def test_beat_schedule_contains_all_periodic_tasks_with_registered_names():
    import app.workers.tasks  # noqa: F401  (registers the tasks)
    from app.workers.celery_app import celery_app

    schedule = celery_app.conf.beat_schedule
    assert set(schedule) == set(EXPECTED_ENTRIES)
    for key, task_name in EXPECTED_ENTRIES.items():
        assert schedule[key]["task"] == task_name
        assert task_name in celery_app.tasks


@pytest.mark.parametrize(
    ("key", "minute", "hour_setting"),
    [
        ("prune-expired-webhook-deliveries", 15, "WEBHOOK_PRUNE_HOUR_UTC"),
        ("prune-expired-notifications", 45, "NOTIFICATION_PRUNE_HOUR_UTC"),
        ("dispatch-daily-review-digests", 0, "DIGEST_DISPATCH_HOUR_UTC"),
        # Weekly digests run every day too: the per-ISO-week claim limits them to one per week.
        ("dispatch-weekly-review-digests", 5, "DIGEST_DISPATCH_HOUR_UTC"),
    ],
)
def test_daily_entries_are_settings_driven_crontabs_that_expire(key, minute, hour_setting):
    from app.workers.celery_app import DAILY_TASK_EXPIRES_SECONDS, celery_app

    entry = celery_app.conf.beat_schedule[key]
    schedule = entry["schedule"]
    assert isinstance(schedule, crontab)
    assert schedule.minute == {minute}
    assert schedule.hour == {getattr(settings, hour_setting)}
    assert schedule.day_of_week == set(range(7))
    assert entry["options"]["expires"] == DAILY_TASK_EXPIRES_SECONDS


def test_digest_dispatch_is_off_by_default():
    assert Settings(**_SECURE).DIGEST_DISPATCH_ENABLED is False


@pytest.mark.parametrize("name", ["WEBHOOK_PRUNE_HOUR_UTC", "NOTIFICATION_PRUNE_HOUR_UTC", "DIGEST_DISPATCH_HOUR_UTC"])
@pytest.mark.parametrize("value", [-1, 24])
def test_out_of_range_hours_are_rejected(name, value):
    with pytest.raises(ValueError, match=name):
        Settings(**_SECURE, **{name: value})


@pytest.mark.parametrize("name", ["WEBHOOK_RETENTION_DAYS", "NOTIFICATION_RETENTION_DAYS"])
def test_non_positive_retention_is_rejected(name):
    with pytest.raises(ValueError, match=name):
        Settings(**_SECURE, **{name: 0})


def test_prune_window_shorter_than_archive_window_is_rejected():
    with pytest.raises(ValueError, match="NOTIFICATION_ARCHIVE_PRUNE_DAYS"):
        Settings(**_SECURE, NOTIFICATION_RETENTION_DAYS=90, NOTIFICATION_ARCHIVE_PRUNE_DAYS=30)


# ── Webhook retention ──


async def test_webhook_prune_task_uses_setting_and_is_idempotent(task_session: AsyncSession):
    from app.workers.tasks import prune_expired_webhook_deliveries_task

    now = utc_now()
    task_session.add_all(
        [
            WebhookDelivery(delivery_id="m-old", event_type="pull_request", status="processed",
                            created_at=now - timedelta(days=12)),
            WebhookDelivery(delivery_id="m-new", event_type="pull_request", status="processed",
                            created_at=now - timedelta(days=2)),
        ]
    )
    await task_session.commit()

    with patch.object(settings, "WEBHOOK_RETENTION_DAYS", 10):
        first = await _run_sync(prune_expired_webhook_deliveries_task)
        second = await _run_sync(prune_expired_webhook_deliveries_task)

    assert first == {"deleted": 1, "days": 10}
    assert second == {"deleted": 0, "days": 10}
    remaining = (await task_session.execute(select(WebhookDelivery.delivery_id))).scalars().all()
    assert "m-new" in remaining and "m-old" not in remaining


# ── Notification retention ──


async def test_notification_prune_task_uses_settings_and_is_idempotent(
    task_session: AsyncSession, organization: Organization
):
    from app.workers.tasks import prune_expired_notifications_task

    user = await _make_user(task_session, organization)
    old = utc_now() - timedelta(days=20)
    task_session.add(
        Notification(
            id=str(uuid.uuid4()), recipient_user_id=user.id, organization_id=organization.id,
            event_type="pr.opened", category="pull_request", severity="low", title="t", message="m",
            is_read=True, is_archived=False, created_at=old, updated_at=old,
        )
    )
    await task_session.commit()

    with patch.object(settings, "NOTIFICATION_RETENTION_DAYS", 10), patch.object(
        settings, "NOTIFICATION_ARCHIVE_PRUNE_DAYS", 400
    ):
        first = await _run_sync(prune_expired_notifications_task)
        second = await _run_sync(prune_expired_notifications_task)

    assert first["soft_archived_count"] == 1 and first["retention_days"] == 10 and first["prune_days"] == 400
    assert second["soft_archived_count"] == 0 and second["hard_pruned_count"] == 0


# ── Daily digest ──


async def test_digest_task_is_a_noop_when_disabled(task_session, organization, mock_provider):
    from app.workers.tasks import dispatch_daily_review_digests_task

    await _make_user(task_session, organization)
    with patch.object(settings, "DIGEST_DISPATCH_ENABLED", False):
        result = await _run_sync(dispatch_daily_review_digests_task)

    assert result == {"skipped": "disabled"}
    assert mock_provider.sent_emails == []


async def test_digest_task_sends_once_per_day_when_run_twice(task_session, organization, mock_provider):
    from app.workers.tasks import dispatch_daily_review_digests_task

    user = await _make_user(task_session, organization)
    with patch.object(settings, "DIGEST_DISPATCH_ENABLED", True):
        first = await _run_sync(dispatch_daily_review_digests_task)
        second = await _run_sync(dispatch_daily_review_digests_task)

    assert first == {"total_users": 1, "sent": 1, "failed": 0, "skipped_already_sent": 0}
    assert second == {"total_users": 1, "sent": 0, "failed": 0, "skipped_already_sent": 1}
    assert len(mock_provider.find_emails_by_recipient(user.email)) == 1


async def test_digest_is_sent_again_on_a_new_day(db_session, organization, mock_provider):
    await _make_user(db_session, organization)
    await db_session.execute(
        NotificationPreference.__table__.update().values(last_digest_sent_at=utc_now() - timedelta(days=1))
    )
    await db_session.commit()

    summary = await DigestService(db_session, email_provider=mock_provider).dispatch_daily_digests()
    assert summary["sent"] == 1 and summary["skipped_already_sent"] == 0


async def test_digest_only_targets_active_daily_subscribers(db_session, organization, mock_provider):
    daily = await _make_user(db_session, organization, frequency="daily")
    await _make_user(db_session, organization, frequency="weekly")
    await _make_user(db_session, organization, frequency="off")
    await _make_user(db_session, organization, frequency="daily", active=False)

    summary = await DigestService(db_session, email_provider=mock_provider).dispatch_daily_digests()

    assert summary == {"total_users": 1, "sent": 1, "failed": 0, "skipped_already_sent": 0}
    assert [e.recipients for e in mock_provider.sent_emails] == [[daily.email]]


async def test_failed_send_releases_claim_so_next_run_retries(db_session, organization, mock_provider):
    user = await _make_user(db_session, organization)
    service = DigestService(db_session, email_provider=mock_provider)

    mock_provider.simulate_failure = True
    failed = await service.dispatch_daily_digests()
    assert failed["failed"] == 1 and failed["sent"] == 0
    marker = await db_session.scalar(
        select(NotificationPreference.last_digest_sent_at).where(NotificationPreference.user_id == user.id)
    )
    assert marker is None

    mock_provider.simulate_failure = False
    retried = await service.dispatch_daily_digests()
    assert retried["sent"] == 1


async def test_one_user_raising_does_not_abort_the_batch(db_session, organization, mock_provider):
    users = [await _make_user(db_session, organization) for _ in range(3)]
    boom_id = sorted(u.id for u in users)[0]
    real_send = mock_provider.send_email

    async def flaky_send(message):
        if message.metadata.get("user_id") == boom_id:
            raise RuntimeError("smtp exploded with secret detail")
        return await real_send(message)

    with patch.object(mock_provider, "send_email", side_effect=flaky_send):
        summary = await DigestService(db_session, email_provider=mock_provider).dispatch_daily_digests()

    assert summary == {"total_users": 3, "sent": 2, "failed": 1, "skipped_already_sent": 0}
    claimed = await db_session.scalar(
        select(func.count()).where(NotificationPreference.last_digest_sent_at.is_not(None))
    )
    # An exception leaves it unknown whether the email went out, so the claim is kept (at most once).
    assert claimed == 3
    again = await DigestService(db_session, email_provider=mock_provider).dispatch_daily_digests()
    assert again["sent"] == 0 and again["skipped_already_sent"] == 3


def test_task_errors_do_not_leak_exception_text():
    from app.workers.tasks import (
        dispatch_daily_review_digests_task,
        dispatch_weekly_review_digests_task,
        prune_expired_notifications_task,
        prune_expired_webhook_deliveries_task,
    )

    leak = "postgres://user:hunter2@db"
    with patch("app.core.database.AsyncSessionLocal", side_effect=RuntimeError(leak)), patch.object(
        settings, "DIGEST_DISPATCH_ENABLED", True
    ):
        results = [
            prune_expired_webhook_deliveries_task(),
            prune_expired_notifications_task(),
            dispatch_daily_review_digests_task(),
            dispatch_weekly_review_digests_task(),
        ]
    for result in results:
        assert result["error"] == 1
        assert leak not in repr(result)


async def _run_sync(task):
    """Run a sync Celery task body (which calls asyncio.run) off the test's event loop."""
    import asyncio

    return await asyncio.to_thread(task)



@pytest.mark.parametrize("frequency", ["daily", "weekly"])
async def test_digest_task_refuses_mock_provider_in_hosted_environment(
    task_session, organization, mock_provider, frequency
):
    await _make_user(task_session, organization, frequency=frequency)
    with patch.object(settings, "DIGEST_DISPATCH_ENABLED", True), patch.object(
        settings, "ENVIRONMENT", "uat"
    ), patch.object(settings, "EMAIL_PROVIDER", "smtp"), patch.object(settings, "SMTP_HOST", None):
        result = await _run_sync(_digest_task(frequency))

    assert result == {"skipped": "no_email_provider"}
    assert mock_provider.sent_emails == []
    marker = await task_session.scalar(select(NotificationPreference.last_digest_sent_at))
    assert marker is None


def _digest_task(frequency: str):
    from app.workers import tasks

    return getattr(tasks, f"dispatch_{frequency}_review_digests_task")


# ── Weekly digest (Issue #200) ──

# Wednesday 2026-11-25 09:00 UTC; its ISO week starts Monday 2026-11-23 00:00 UTC.
_WEDNESDAY = datetime(2026, 11, 25, 9, 0, tzinfo=timezone.utc)
_WEEK_START = datetime(2026, 11, 23, tzinfo=timezone.utc)


async def _set_marker(session: AsyncSession, value: datetime | None) -> None:
    await session.execute(NotificationPreference.__table__.update().values(last_digest_sent_at=value))
    await session.commit()


def _at(moment: datetime):
    return patch("app.services.digest_service.utc_now", return_value=moment)


def test_iso_week_start_is_monday_midnight_utc():
    from app.services.digest_service import start_of_iso_week

    assert start_of_iso_week(_WEDNESDAY) == _WEEK_START
    assert start_of_iso_week(_WEEK_START) == _WEEK_START
    sunday_night = datetime(2026, 11, 29, 23, 59, 59, tzinfo=timezone.utc)
    assert start_of_iso_week(sunday_night) == _WEEK_START


async def test_weekly_task_is_a_noop_when_disabled(task_session, organization, mock_provider):
    from app.workers.tasks import dispatch_weekly_review_digests_task

    await _make_user(task_session, organization, frequency="weekly")
    with patch.object(settings, "DIGEST_DISPATCH_ENABLED", False):
        result = await _run_sync(dispatch_weekly_review_digests_task)

    assert result == {"skipped": "disabled"}
    assert mock_provider.sent_emails == []


async def test_weekly_task_sends_once_when_run_twice(task_session, organization, mock_provider):
    from app.workers.tasks import dispatch_weekly_review_digests_task

    user = await _make_user(task_session, organization, frequency="weekly")
    with patch.object(settings, "DIGEST_DISPATCH_ENABLED", True):
        first = await _run_sync(dispatch_weekly_review_digests_task)
        second = await _run_sync(dispatch_weekly_review_digests_task)

    assert first == {"total_users": 1, "sent": 1, "failed": 0, "skipped_already_sent": 0}
    assert second == {"total_users": 1, "sent": 0, "failed": 0, "skipped_already_sent": 1}
    emails = mock_provider.find_emails_by_recipient(user.email)
    assert len(emails) == 1
    assert "Weekly Summary" in emails[0].subject


@pytest.mark.parametrize(
    ("marker", "sent"),
    [
        (None, 1),
        (_WEEK_START - timedelta(seconds=1), 1),  # last Sunday 23:59:59: a previous week
        (_WEEK_START - timedelta(days=6), 1),  # last Tuesday: within 7 days but a previous ISO week
        (_WEEK_START + timedelta(minutes=1), 0),  # this Monday 00:01: already served this week
        (_WEDNESDAY - timedelta(hours=1), 0),
    ],
)
async def test_weekly_claim_boundary_is_the_start_of_the_iso_week(
    db_session, organization, mock_provider, marker, sent
):
    await _make_user(db_session, organization, frequency="weekly")
    await _set_marker(db_session, marker)

    with _at(_WEDNESDAY):
        summary = await DigestService(db_session, email_provider=mock_provider).dispatch_weekly_digests()

    assert summary["sent"] == sent and summary["skipped_already_sent"] == 1 - sent


async def test_weekly_digest_sends_nothing_more_for_the_rest_of_the_week(db_session, organization, mock_provider):
    user = await _make_user(db_session, organization, frequency="weekly")
    service = DigestService(db_session, email_provider=mock_provider)

    for day in range(7):  # Monday .. Sunday, one run each day
        with _at(_WEEK_START + timedelta(days=day, hours=8)):
            await service.dispatch_weekly_digests()
    assert len(mock_provider.find_emails_by_recipient(user.email)) == 1

    with _at(_WEEK_START + timedelta(days=7, hours=8)):  # next Monday
        next_week = await service.dispatch_weekly_digests()
    assert next_week["sent"] == 1


async def test_weekly_digest_only_targets_active_weekly_subscribers(db_session, organization, mock_provider):
    weekly = await _make_user(db_session, organization, frequency="weekly")
    await _make_user(db_session, organization, frequency="daily")
    await _make_user(db_session, organization, frequency="off")
    await _make_user(db_session, organization, frequency="weekly", active=False)
    unsubscribed = await _make_user(db_session, organization, frequency="weekly")
    await db_session.execute(
        NotificationPreference.__table__.update()
        .where(NotificationPreference.user_id == unsubscribed.id)
        .values(email_daily_digest=False)
    )
    await db_session.commit()

    summary = await DigestService(db_session, email_provider=mock_provider).dispatch_weekly_digests()

    assert summary == {"total_users": 1, "sent": 1, "failed": 0, "skipped_already_sent": 0}
    assert [e.recipients for e in mock_provider.sent_emails] == [[weekly.email]]


async def test_daily_and_weekly_runs_each_reach_only_their_own_users(task_session, organization, mock_provider):
    from app.workers.tasks import dispatch_daily_review_digests_task, dispatch_weekly_review_digests_task

    daily = await _make_user(task_session, organization, frequency="daily")
    weekly = await _make_user(task_session, organization, frequency="weekly")
    off = await _make_user(task_session, organization, frequency="off")

    with patch.object(settings, "DIGEST_DISPATCH_ENABLED", True):
        for _ in range(2):
            await _run_sync(dispatch_daily_review_digests_task)
            await _run_sync(dispatch_weekly_review_digests_task)

    daily_mail = mock_provider.find_emails_by_recipient(daily.email)
    weekly_mail = mock_provider.find_emails_by_recipient(weekly.email)
    assert len(daily_mail) == 1 and "Daily Summary" in daily_mail[0].subject
    assert len(weekly_mail) == 1 and "Weekly Summary" in weekly_mail[0].subject
    assert mock_provider.find_emails_by_recipient(off.email) == []


async def test_switching_frequency_never_sends_two_digests_in_one_day(db_session, organization, mock_provider):
    user = await _make_user(db_session, organization, frequency="weekly")
    service = DigestService(db_session, email_provider=mock_provider)
    monday = _WEEK_START + timedelta(hours=8)

    with _at(monday):
        assert (await service.dispatch_weekly_digests())["sent"] == 1
    await db_session.execute(NotificationPreference.__table__.update().values(digest_frequency="daily"))
    await db_session.commit()
    with _at(monday + timedelta(minutes=30)):
        assert (await service.dispatch_daily_digests())["sent"] == 0
    with _at(monday + timedelta(days=1)):
        assert (await service.dispatch_daily_digests())["sent"] == 1

    assert len(mock_provider.find_emails_by_recipient(user.email)) == 2


async def test_weekly_digest_covers_the_last_seven_days(db_session, organization, mock_provider):
    weekly = await _make_user(db_session, organization, frequency="weekly")
    daily = await _make_user(db_session, organization, frequency="daily")
    repo = Repository(
        id=str(uuid.uuid4()), organization_id=organization.id, github_repo_id=424242, name="api",
        full_name=f"{organization.slug}/api", owner_login=organization.slug, default_branch="main",
    )
    db_session.add(repo)
    await db_session.flush()
    for number, age in ((1, timedelta(days=5)), (2, timedelta(days=9))):
        pr = PullRequest(
            id=str(uuid.uuid4()), repository_id=repo.id, pr_number=number, title=f"PR {number}",
            author_login="dev", source_branch="feat", target_branch="main", state="open",
            head_sha="a" * 40, base_sha="b" * 40,
        )
        db_session.add(pr)
        await db_session.flush()
        db_session.add(
            Review(
                id=str(uuid.uuid4()), pull_request_id=pr.id, repository_id=repo.id, commit_sha="a" * 40,
                status="completed", conclusion="approved", total_findings=0, created_at=utc_now() - age,
            )
        )
    await db_session.commit()

    service = DigestService(db_session, email_provider=mock_provider)
    await service.dispatch_weekly_digests()
    await service.dispatch_daily_digests()

    [weekly_mail] = mock_provider.find_emails_by_recipient(weekly.email)
    [daily_mail] = mock_provider.find_emails_by_recipient(daily.email)
    assert weekly_mail.metadata["total_prs"] == 1  # the 5-day-old review, not the 9-day-old one
    assert daily_mail.metadata["total_prs"] == 0


async def test_failed_weekly_send_releases_claim_so_the_next_day_catches_up(
    db_session, organization, mock_provider
):
    user = await _make_user(db_session, organization, frequency="weekly")
    service = DigestService(db_session, email_provider=mock_provider)

    mock_provider.simulate_failure = True
    with _at(_WEEK_START + timedelta(hours=8)):  # Monday's run fails cleanly
        failed = await service.dispatch_weekly_digests()
    assert failed["failed"] == 1 and failed["sent"] == 0
    marker = await db_session.scalar(
        select(NotificationPreference.last_digest_sent_at).where(NotificationPreference.user_id == user.id)
    )
    assert marker is None

    mock_provider.simulate_failure = False
    with _at(_WEEK_START + timedelta(days=1, hours=8)):  # Tuesday's run catches up
        retried = await service.dispatch_weekly_digests()
    assert retried["sent"] == 1
