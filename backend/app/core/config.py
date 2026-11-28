"""Application Configuration."""

from typing import List, Literal, Optional, Set

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.secret_policy import secret_weakness, url_password_weakness

INSECURE_DEFAULT_SECRET_KEYS: Set[str] = {
    "revora-super-secret-key-for-development-only-min-32-chars",
    "secret",
    "changeme",
    "password",
    "dev-secret",
    # Example values that appeared in published deployment docs; anyone could have copied them.
    "prod_super_secret_key_minimum_32_characters_with_high_entropy",
}

INSECURE_DEFAULT_ENCRYPTION_KEYS: Set[str] = {
    "0123456789abcdef0123456789abcdef",
    "key",
    "encryption-key",
    "default-fernet-key-32-chars-long!",
    "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
}


HOSTED_ENVIRONMENTS: Set[str] = {"uat", "staging", "prod", "production"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Environment & Server
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "text"  # "text" or "json"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    PROJECT_NAME: str = "REVORA"
    API_V1_STR: str = "/api/v1"
    FRONTEND_URL: str = "http://localhost:5173"
    UAT_DOMAIN: Optional[str] = None
    OTEL_ENABLED: bool = False
    OTEL_SERVICE_NAME: str = "revora-backend"
    SENTRY_DSN: Optional[str] = None  # error tracking is disabled when unset
    SENTRY_RELEASE: Optional[str] = None
    SENTRY_TRACES_SAMPLE_RATE: float = 0.0
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]

    # Database
    # Default to sqlite+aiosqlite for local development & mock-free testing without requiring docker/external DB
    DATABASE_URL: str = "sqlite+aiosqlite:///./revora.db"
    DATABASE_ECHO: bool = False
    AUTO_MIGRATE: bool = True

    # Security & JWT
    SECRET_KEY: str = "revora-super-secret-key-for-development-only-min-32-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    ENCRYPTION_KEY: str = "0123456789abcdef0123456789abcdef"  # 32 bytes

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"
    USE_CELERY: bool = False

    # Durable review job execution (Issue #113)
    REVIEW_JOB_MAX_ATTEMPTS: int = 5
    # A running job renews its lease every HEARTBEAT seconds from a background task (Issue #183), so the lease only
    # has to outlive a few missed heartbeats, not the whole job. A dead worker's job is recovered after at most
    # LEASE + SWEEP_INTERVAL seconds.
    REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS: int = 20
    REVIEW_JOB_LEASE_SECONDS: int = 60  # must be at least 3 x REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS
    REVIEW_JOB_SOFT_TIME_LIMIT_SECONDS: int = 600
    REVIEW_JOB_HARD_TIME_LIMIT_SECONDS: int = 660
    REVIEW_JOB_RETRY_BASE_SECONDS: int = 15
    REVIEW_JOB_RETRY_MAX_SECONDS: int = 900
    REVIEW_JOB_REDISPATCH_AFTER_SECONDS: int = 120  # re-enqueue queued jobs whose task was never sent/consumed
    REVIEW_JOB_SWEEP_INTERVAL_SECONDS: int = 15  # must not exceed REVIEW_JOB_LEASE_SECONDS
    METRICS_TOKEN: Optional[str] = None  # bearer token required to scrape /metrics when set

    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 120
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20
    RATE_LIMIT_WEBHOOK_PER_MINUTE: int = 180
    RATE_LIMIT_TOKEN_PER_MINUTE: int = 300
    RATE_LIMIT_ORG_PER_MINUTE: int = 1000
    RATE_LIMIT_REPO_PER_MINUTE: int = 200
    # Redis-outage policy for security tiers (auth, token, IP). Unset → fail closed in hosted
    # environments, fail open (in-memory fallback) in development. Webhook ingestion tiers always
    # degrade to the in-memory limiter regardless (Issue #222).
    RATE_LIMIT_FAIL_CLOSED: Optional[bool] = None
    TRUSTED_PROXIES: str = "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,testclient"

    # GitHub App
    GITHUB_APP_ID: Optional[str] = None
    # Public slug of the GitHub App (github.com/apps/<slug>); enables the install link in onboarding (Issue #145).
    GITHUB_APP_SLUG: Optional[str] = None
    GITHUB_APP_PRIVATE_KEY: Optional[str] = None
    GITHUB_PRIVATE_KEY: Optional[str] = None  # Alias for GITHUB_APP_PRIVATE_KEY
    GITHUB_APP_PRIVATE_KEY_PATH: Optional[str] = None
    GITHUB_WEBHOOK_SECRET: Optional[str] = None
    GITHUB_CLIENT_ID: Optional[str] = None
    GITHUB_CLIENT_SECRET: Optional[str] = None
    GITHUB_REDIRECT_URI: Optional[str] = None

    @property
    def effective_github_private_key(self) -> Optional[str]:
        return self.GITHUB_APP_PRIVATE_KEY or self.GITHUB_PRIVATE_KEY

    # AI Provider Defaults
    AI_PROVIDER: str = "gemini"
    AI_MODEL_NAME: str = "gemini-1.5-pro"
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL_NAME: str = "gpt-4o-mini"
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL_NAME: str = "claude-3-5-sonnet-20241022"
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL_NAME: str = "llama-3.3-70b-versatile"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL_NAME: str = "llama3"
    # Optional JSON overriding/extending built-in model prices (USD per million tokens), e.g.
    # {"anthropic": {"claude-opus-5-5": {"input": 4, "output": 20}}}. See docs/operations/ai-observability.md.
    AI_MODEL_PRICING_JSON: Optional[str] = None

    # Pagination Defaults
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    # Static Scanner Concurrency & Limits (Issue #52)
    SCANNER_CONCURRENCY_LIMIT: int = 4
    MAX_SCAN_FILE_SIZE: int = 1024 * 1024  # 1 MB
    MAX_DIFF_LINES: int = 50_000

    # Diff analysis request bounds (Issue #106)
    MAX_DIFF_BYTES: int = 2 * 1024 * 1024  # 2 MB of diff_text
    MAX_DIFF_FILES: int = 300
    MAX_SCAN_FILE_LINES: int = 10_000
    SCANNER_TIMEOUT_SECONDS: float = 10.0
    # Per-process limits for scanner binaries on POSIX hosts (Issue #226).
    SCANNER_MAX_MEMORY_MB: int = 1024  # RLIMIT_AS
    SCANNER_MAX_FILE_WRITE_MB: int = 64  # RLIMIT_FSIZE

    # Webhook Security & Retention (Issue #53, #109)
    WEBHOOK_MAX_AGE_SECONDS: int = 600  # 10 minutes replay defense
    WEBHOOK_MAX_FUTURE_SKEW_SECONDS: int = 60  # 60s max forward clock skew
    WEBHOOK_MAX_PAYLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB maximum webhook payload size
    WEBHOOK_REQUIRE_TIMESTAMP: bool = True  # Strict timestamp requirement for replay defense
    WEBHOOK_RETENTION_DAYS: int = 30

    # JWT Refresh & Expiry
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # Auth & Cookie Security (Issue #102)
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: Optional[str] = None

    # Email Delivery & Provider Abstraction (Issue #96)
    EMAIL_PROVIDER: str = "mock"  # "mock", "console", "smtp"
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: str = "notifications@revora.dev"
    SMTP_FROM_NAME: str = "REVORA Intelligence"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: float = 10.0

    # Notification Retention & Archival Policy (Issue #96)
    NOTIFICATION_RETENTION_DAYS: int = 90  # Soft-archive read non-security notifications > 90 days
    NOTIFICATION_ARCHIVE_PRUNE_DAYS: int = 180  # Hard-prune archived non-security notifications > 180 days
    NOTIFICATION_SECURITY_RETENTION_DAYS: int = 1095  # 3 years minimum compliance retention for security findings

    # Periodic maintenance on Celery beat (Issue #181). Hours are UTC; beat reads them at start-up.
    WEBHOOK_PRUNE_HOUR_UTC: int = 2
    NOTIFICATION_PRUNE_HOUR_UTC: int = 3
    DIGEST_DISPATCH_HOUR_UTC: int = 8
    DIGEST_DISPATCH_ENABLED: bool = False  # sends email to subscribed users: enable explicitly, UAT before prod

    @property
    def is_hosted(self) -> bool:
        """True for environments that must run durable (Celery) background execution."""
        return self.ENVIRONMENT.lower() in HOSTED_ENVIRONMENTS

    @property
    def rate_limit_fail_closed(self) -> bool:
        """Effective Redis-outage policy for security rate-limit tiers (Issue #222)."""
        if self.RATE_LIMIT_FAIL_CLOSED is not None:
            return self.RATE_LIMIT_FAIL_CLOSED
        return self.is_hosted

    @model_validator(mode="after")
    def validate_durable_execution(self) -> "Settings":
        if self.is_hosted and not self.USE_CELERY:
            raise ValueError(
                f"USE_CELERY must be true in the '{self.ENVIRONMENT.lower()}' environment: "
                "process-local background tasks are lost on restart (see docs/deployment/environment-variables.md)."
            )
        if self.REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS < 1:
            raise ValueError("REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS must be at least 1.")
        if self.REVIEW_JOB_LEASE_SECONDS < 3 * self.REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS:
            raise ValueError(
                "REVIEW_JOB_LEASE_SECONDS must be at least 3 x REVIEW_JOB_HEARTBEAT_INTERVAL_SECONDS "
                "so a healthy job survives two missed heartbeats."
            )
        if not 1 <= self.REVIEW_JOB_SWEEP_INTERVAL_SECONDS <= self.REVIEW_JOB_LEASE_SECONDS:
            raise ValueError("REVIEW_JOB_SWEEP_INTERVAL_SECONDS must be between 1 and REVIEW_JOB_LEASE_SECONDS.")
        if self.REVIEW_JOB_SOFT_TIME_LIMIT_SECONDS >= self.REVIEW_JOB_HARD_TIME_LIMIT_SECONDS:
            raise ValueError("REVIEW_JOB_SOFT_TIME_LIMIT_SECONDS must be less than REVIEW_JOB_HARD_TIME_LIMIT_SECONDS.")
        if self.REVIEW_JOB_MAX_ATTEMPTS < 1:
            raise ValueError("REVIEW_JOB_MAX_ATTEMPTS must be at least 1.")
        return self

    @model_validator(mode="after")
    def validate_periodic_maintenance(self) -> "Settings":
        for name in ("WEBHOOK_PRUNE_HOUR_UTC", "NOTIFICATION_PRUNE_HOUR_UTC", "DIGEST_DISPATCH_HOUR_UTC"):
            if not 0 <= getattr(self, name) <= 23:
                raise ValueError(f"{name} must be between 0 and 23.")
        for name in ("WEBHOOK_RETENTION_DAYS", "NOTIFICATION_RETENTION_DAYS", "NOTIFICATION_ARCHIVE_PRUNE_DAYS"):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1.")
        if self.NOTIFICATION_ARCHIVE_PRUNE_DAYS < self.NOTIFICATION_RETENTION_DAYS:
            raise ValueError("NOTIFICATION_ARCHIVE_PRUNE_DAYS must not be less than NOTIFICATION_RETENTION_DAYS.")
        return self

    @model_validator(mode="after")
    def validate_ai_model_pricing(self) -> "Settings":
        # Fail fast on a malformed price override rather than silently mis-costing every call.
        from app.core.ai_pricing import PricingConfigError, parse_pricing_overrides

        try:
            parse_pricing_overrides(self.AI_MODEL_PRICING_JSON)
        except PricingConfigError as exc:
            raise ValueError(str(exc)) from exc
        return self

    @model_validator(mode="after")
    def validate_environment_security(self) -> "Settings":
        env = self.ENVIRONMENT.lower()
        if env not in HOSTED_ENVIRONMENTS:
            return self
        self.COOKIE_SECURE = True
        problems = self._hosted_security_problems()
        if problems:
            # Report every problem at once; reasons name the setting but never echo its value.
            raise ValueError(
                f"CRITICAL SECURITY FAILURE: insecure configuration for the '{env}' environment:\n"
                + "\n".join(f"  - {problem}" for problem in problems)
            )
        return self

    def _hosted_security_problems(self) -> List[str]:
        """Secret-strength and security-config checks for hosted environments (Issue #224)."""
        problems: List[str] = []

        def check_secret(name: str, value: Optional[str], denylist: Optional[Set[str]] = None) -> None:
            reason = secret_weakness(value, denylist or ())
            if reason:
                problems.append(f"{name} {reason}")

        check_secret("SECRET_KEY", self.SECRET_KEY, INSECURE_DEFAULT_SECRET_KEYS)
        check_secret("ENCRYPTION_KEY", self.ENCRYPTION_KEY, INSECURE_DEFAULT_ENCRYPTION_KEYS)
        if self.SECRET_KEY and self.SECRET_KEY == self.ENCRYPTION_KEY:
            problems.append("SECRET_KEY and ENCRYPTION_KEY must be different keys")
        if self.METRICS_TOKEN:
            check_secret("METRICS_TOKEN", self.METRICS_TOKEN)

        # GitHub App: every inbound delivery is authenticated by the webhook HMAC secret.
        if self.GITHUB_APP_ID:
            check_secret("GITHUB_WEBHOOK_SECRET (required when GITHUB_APP_ID is set)", self.GITHUB_WEBHOOK_SECRET)
            if not (self.effective_github_private_key or self.GITHUB_APP_PRIVATE_KEY_PATH):
                problems.append("GITHUB_APP_PRIVATE_KEY (or _PATH) is required when GITHUB_APP_ID is set")
        elif self.GITHUB_WEBHOOK_SECRET:
            check_secret("GITHUB_WEBHOOK_SECRET", self.GITHUB_WEBHOOK_SECRET)
        if self.GITHUB_CLIENT_ID and not self.GITHUB_CLIENT_SECRET:
            problems.append("GITHUB_CLIENT_SECRET is required when GITHUB_CLIENT_ID is set")

        if self.DATABASE_URL.lower().startswith("sqlite"):
            problems.append("DATABASE_URL must point to PostgreSQL, not SQLite")
        for name in ("DATABASE_URL", "REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"):
            reason = url_password_weakness(getattr(self, name))
            if reason:
                problems.append(f"{name} {reason}")

        # Cookie sessions (#218) rely on SameSite for CSRF protection; credentials + '*' is unsafe.
        if self.COOKIE_SAMESITE == "none":
            problems.append("COOKIE_SAMESITE=none exposes cookie sessions to CSRF; use 'lax' or 'strict'")
        if "*" in self.CORS_ORIGINS:
            problems.append("CORS_ORIGINS must list explicit origins, not '*' (credentials are allowed)")

        return problems


settings = Settings()

