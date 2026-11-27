"""Hosted-environment secret strength and security-config validation (Issue #224)."""

import secrets

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.core.config import Settings
from app.core.secret_policy import secret_weakness, url_password_weakness


def strong() -> str:
    return secrets.token_urlsafe(48)


def hosted(**overrides) -> Settings:
    """A fully valid production configuration, with overrides applied."""
    base = dict(
        _env_file=None,
        ENVIRONMENT="production",
        USE_CELERY=True,
        SECRET_KEY=strong(),
        ENCRYPTION_KEY=strong(),
        DATABASE_URL=f"postgresql+asyncpg://revora:{strong()}@db:5432/revora",
        REDIS_URL=f"redis://:{strong()}@redis:6379/0",
        CELERY_BROKER_URL=f"redis://:{strong()}@redis:6379/0",
        CELERY_RESULT_BACKEND=f"redis://:{strong()}@redis:6379/0",
        CORS_ORIGINS=["https://app.revora.dev"],
    )
    base.update(overrides)
    return Settings(**base)


def problems_for(**overrides) -> str:
    with pytest.raises(ValidationError) as exc:
        hosted(**overrides)
    return str(exc.value)


# --- secret_weakness ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        secrets.token_urlsafe(32),
        secrets.token_urlsafe(48),
        secrets.token_hex(16),
        secrets.token_hex(32),
        Fernet.generate_key().decode(),
    ],
)
def test_generated_secrets_are_accepted(value):
    assert secret_weakness(value) is None


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        (None, "is not set"),
        ("", "is not set"),
        ("short-secret", "at least 32 characters"),
        ("s" * 48, "repeated pattern"),
        ("0123456789abcdef" * 2, "repeated pattern"),
        ("password" * 4, "repeated pattern"),
        ("abcdefghijklmnopqrstuvwxyz012345", "sequential pattern"),
        ("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaab", "distinct characters"),
        ("REPLACE_WITH_A_STRONG_SECRET_VALUE_1234567", "placeholder"),
        # Previously shipped in .env.example; long and varied enough to pass entropy checks.
        ("change-this-in-uat-to-a-very-secure-random-32-char-string-min32", "placeholder"),
        ("ChangeMe-q8Zr41Lp0Xv7Tn2Wk9Ys3Bd6Hf5Jm1Nc", "placeholder"),
    ],
)
def test_weak_secrets_are_rejected(value, reason):
    assert reason in (secret_weakness(value) or "")


def test_denylist_is_case_insensitive():
    assert "known default" in secret_weakness("ChangeMe-Value-Long-Enough-0000000000", {"changeme-value-long-enough-0000000000"})


def test_reasons_never_contain_the_secret():
    for weak in ["s" * 48, "short", "password" * 4]:
        assert weak not in (secret_weakness(weak) or "")


@pytest.mark.parametrize(
    ("url", "weak"),
    [
        ("postgresql+asyncpg://revora:postgres@db/revora", True),
        ("postgresql+asyncpg://revora:ChangeMe@db/revora", True),
        ("redis://:password@redis:6379/0", True),
        ("redis://:REPLACE_WITH_STRONG_REDIS_PASSWORD@redis:6379/0", True),
        ("redis://redis:6379/0", False),  # no credentials: managed/VPC auth is allowed
        (f"redis://:{secrets.token_urlsafe(24)}@redis:6379/0", False),
        (None, False),
    ],
)
def test_url_password_weakness(url, weak):
    assert (url_password_weakness(url) is not None) is weak


# --- Settings validation -----------------------------------------------------------------------


def test_valid_hosted_configuration_boots():
    settings = hosted()
    assert settings.COOKIE_SECURE is True


def test_development_is_not_validated():
    Settings(_env_file=None, ENVIRONMENT="development", SECRET_KEY="dev", ENCRYPTION_KEY="dev")


@pytest.mark.parametrize("env", ["uat", "staging", "prod", "production"])
def test_every_hosted_environment_is_validated(env):
    with pytest.raises(ValidationError, match="SECRET_KEY is a repeated pattern"):
        hosted(ENVIRONMENT=env, SECRET_KEY="s" * 48)


def test_low_entropy_keys_rejected_and_values_not_leaked():
    message = problems_for(SECRET_KEY="s" * 48, ENCRYPTION_KEY="k" * 32)
    assert "SECRET_KEY is a repeated pattern" in message
    assert "ENCRYPTION_KEY is a repeated pattern" in message
    assert "s" * 48 not in message and "k" * 32 not in message


def test_published_default_keys_rejected():
    message = problems_for(
        SECRET_KEY="revora-super-secret-key-for-development-only-min-32-chars",
        ENCRYPTION_KEY="0123456789abcdef0123456789abcdef",
    )
    assert "SECRET_KEY is a known default" in message
    assert "ENCRYPTION_KEY is a known default" in message


def test_secret_and_encryption_keys_must_differ():
    shared = strong()
    assert "must be different keys" in problems_for(SECRET_KEY=shared, ENCRYPTION_KEY=shared)


def test_weak_metrics_token_rejected_but_unset_is_fine():
    assert "METRICS_TOKEN" in problems_for(METRICS_TOKEN="metrics")
    hosted(METRICS_TOKEN=None)
    hosted(METRICS_TOKEN=strong())


def test_github_app_requires_strong_webhook_secret_and_private_key():
    message = problems_for(GITHUB_APP_ID="123456", GITHUB_WEBHOOK_SECRET="test")
    assert "GITHUB_WEBHOOK_SECRET (required when GITHUB_APP_ID is set) must be at least 32" in message
    assert "GITHUB_APP_PRIVATE_KEY (or _PATH) is required" in message
    hosted(GITHUB_APP_ID="123456", GITHUB_WEBHOOK_SECRET=strong(), GITHUB_APP_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----")


def test_empty_github_app_id_from_compose_counts_as_unset():
    """docker-compose passes GITHUB_APP_ID=${UNSET_VAR} as an empty string."""
    hosted(GITHUB_APP_ID="", GITHUB_WEBHOOK_SECRET="", GITHUB_PRIVATE_KEY="")


def test_oauth_client_requires_secret():
    assert "GITHUB_CLIENT_SECRET is required" in problems_for(GITHUB_CLIENT_ID="Iv1.abc")


def test_hosted_database_must_not_be_sqlite():
    assert "must point to PostgreSQL" in problems_for(DATABASE_URL="sqlite+aiosqlite:///./revora.db")


def test_default_service_passwords_rejected():
    message = problems_for(
        DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/revora",
        REDIS_URL="redis://:redis@redis:6379/0",
    )
    assert "DATABASE_URL contains a default or well-known password" in message
    assert "REDIS_URL contains a default or well-known password" in message
    assert "postgres:postgres" not in message


def test_cookie_samesite_none_rejected():
    assert "COOKIE_SAMESITE=none" in problems_for(COOKIE_SAMESITE="none")


def test_wildcard_cors_rejected():
    assert "CORS_ORIGINS must list explicit origins" in problems_for(CORS_ORIGINS=["*"])


def test_all_problems_reported_in_one_error():
    message = problems_for(
        SECRET_KEY="short",
        ENCRYPTION_KEY="k" * 32,
        DATABASE_URL="sqlite+aiosqlite:///./revora.db",
        COOKIE_SAMESITE="none",
    )
    for fragment in ("SECRET_KEY", "ENCRYPTION_KEY", "DATABASE_URL", "COOKIE_SAMESITE"):
        assert fragment in message
