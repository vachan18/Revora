"""Centralized Event Catalog & Notification Metadata (Issue #91, #92).

Defines typed domain events, categories, severities, and source modules across REVORA
to ensure all notifications originate from verified application lifecycle triggers.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional


class NotificationCategory(str, Enum):
    """Broad domain classification for routing, filtering, and digests."""

    SECURITY = "security"
    PULL_REQUEST = "pull_request"
    REPOSITORY = "repository"
    AI_ENGINE = "ai_engine"
    SYSTEM = "system"
    ACCOUNT = "account"


class NotificationSeverity(str, Enum):
    """Operational urgency and compliance classification."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class NotificationSourceModule(str, Enum):
    """Internal subsystem originating the notification."""

    SECURITY_SCANNER = "security_scanner"
    REVIEW_PIPELINE = "review_pipeline"
    WEBHOOK_LISTENER = "webhook_listener"
    AI_MANAGER = "ai_manager"
    SYSTEM = "system"
    ACCOUNT = "account"


class NotificationEventType(str, Enum):
    """Typed domain events catalog covering security, PRs, repos, AI, system, and accounts."""

    # Security Events
    CRITICAL_FINDING = "security.critical_finding"
    HIGH_FINDING = "security.high_finding"
    SECRET_EXPOSED = "security.secret_exposed"
    SCAN_COMPLETED = "security.scan_completed"
    SCAN_FAILED = "security.scan_failed"
    FINDING_RESOLVED = "security.finding_resolved"
    GATE_BLOCKED = "security.gate_blocked"

    # Pull Request Events
    PR_OPENED = "pr.opened"
    REVIEW_STARTED = "pr.review_started"
    REVIEW_COMPLETED = "pr.review_completed"
    REVIEW_FAILED = "pr.review_failed"
    COMMENT_PUBLISHED = "pr.comment_published"
    PUBLISH_FAILED = "pr.publish_failed"
    PR_SYNCHRONIZED = "pr.synchronized"

    # Repository Events
    REPO_CONNECTED = "repo.connected"
    REPO_DISCONNECTED = "repo.disconnected"
    APP_INSTALLED = "repo.app_installed"
    APP_UNINSTALLED = "repo.app_uninstalled"
    SYNC_COMPLETED = "repo.sync_completed"
    SYNC_FAILED = "repo.sync_failed"
    WEBHOOK_FAILED = "webhook.delivery_failed"

    # AI Engine Events
    PROVIDER_FAILED = "ai.provider_failed"
    PROVIDER_RECOVERED = "ai.provider_recovered"
    QUOTA_EXCEEDED = "ai.quota_exceeded"
    RATE_LIMITED = "ai.rate_limited"
    MODEL_SWITCHED = "ai.model_switched"

    # System Events
    WORKER_UNAVAILABLE = "system.worker_unavailable"
    DB_DEGRADATION = "system.db_degradation"
    MAINTENANCE = "system.maintenance"

    # Account Events
    GITHUB_LINKED = "account.github_linked"
    PREFERENCES_UPDATED = "account.preferences_updated"
    SECURITY_ALERT = "account.security_alert"


@dataclass(frozen=True)
class EventMetadata:
    """Canonical registry metadata for a registered domain event."""

    event_type: str
    category: NotificationCategory
    default_severity: NotificationSeverity
    default_source_module: NotificationSourceModule
    display_title: str


EVENT_CATALOG_REGISTRY: Dict[str, EventMetadata] = {
    # Security
    NotificationEventType.CRITICAL_FINDING.value: EventMetadata(
        event_type=NotificationEventType.CRITICAL_FINDING.value,
        category=NotificationCategory.SECURITY,
        default_severity=NotificationSeverity.CRITICAL,
        default_source_module=NotificationSourceModule.SECURITY_SCANNER,
        display_title="Critical Security Finding Detected",
    ),
    NotificationEventType.HIGH_FINDING.value: EventMetadata(
        event_type=NotificationEventType.HIGH_FINDING.value,
        category=NotificationCategory.SECURITY,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.SECURITY_SCANNER,
        display_title="High Severity Vulnerability Detected",
    ),
    NotificationEventType.SECRET_EXPOSED.value: EventMetadata(
        event_type=NotificationEventType.SECRET_EXPOSED.value,
        category=NotificationCategory.SECURITY,
        default_severity=NotificationSeverity.CRITICAL,
        default_source_module=NotificationSourceModule.SECURITY_SCANNER,
        display_title="Exposed Secret / Credential Leaked",
    ),
    NotificationEventType.SCAN_COMPLETED.value: EventMetadata(
        event_type=NotificationEventType.SCAN_COMPLETED.value,
        category=NotificationCategory.SECURITY,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.SECURITY_SCANNER,
        display_title="Security Scanner Execution Completed",
    ),
    NotificationEventType.SCAN_FAILED.value: EventMetadata(
        event_type=NotificationEventType.SCAN_FAILED.value,
        category=NotificationCategory.SECURITY,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.SECURITY_SCANNER,
        display_title="Security Scanner Execution Failed",
    ),
    NotificationEventType.FINDING_RESOLVED.value: EventMetadata(
        event_type=NotificationEventType.FINDING_RESOLVED.value,
        category=NotificationCategory.SECURITY,
        default_severity=NotificationSeverity.LOW,
        default_source_module=NotificationSourceModule.SECURITY_SCANNER,
        display_title="Security Finding Resolved",
    ),
    NotificationEventType.GATE_BLOCKED.value: EventMetadata(
        event_type=NotificationEventType.GATE_BLOCKED.value,
        category=NotificationCategory.SECURITY,
        default_severity=NotificationSeverity.CRITICAL,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Pull Request Quality Gate Blocked",
    ),
    # Pull Request
    NotificationEventType.PR_OPENED.value: EventMetadata(
        event_type=NotificationEventType.PR_OPENED.value,
        category=NotificationCategory.PULL_REQUEST,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Pull Request Opened",
    ),
    NotificationEventType.REVIEW_STARTED.value: EventMetadata(
        event_type=NotificationEventType.REVIEW_STARTED.value,
        category=NotificationCategory.PULL_REQUEST,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Automated Pull Request Review Started",
    ),
    NotificationEventType.REVIEW_COMPLETED.value: EventMetadata(
        event_type=NotificationEventType.REVIEW_COMPLETED.value,
        category=NotificationCategory.PULL_REQUEST,
        default_severity=NotificationSeverity.LOW,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Pull Request Review Completed",
    ),
    NotificationEventType.REVIEW_FAILED.value: EventMetadata(
        event_type=NotificationEventType.REVIEW_FAILED.value,
        category=NotificationCategory.PULL_REQUEST,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Pull Request Review Failed",
    ),
    NotificationEventType.COMMENT_PUBLISHED.value: EventMetadata(
        event_type=NotificationEventType.COMMENT_PUBLISHED.value,
        category=NotificationCategory.PULL_REQUEST,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Review Comments Published",
    ),
    NotificationEventType.PUBLISH_FAILED.value: EventMetadata(
        event_type=NotificationEventType.PUBLISH_FAILED.value,
        category=NotificationCategory.PULL_REQUEST,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Review Comment Publishing Failed",
    ),
    NotificationEventType.PR_SYNCHRONIZED.value: EventMetadata(
        event_type=NotificationEventType.PR_SYNCHRONIZED.value,
        category=NotificationCategory.PULL_REQUEST,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.REVIEW_PIPELINE,
        display_title="Pull Request Synchronized",
    ),
    # Repository
    NotificationEventType.REPO_CONNECTED.value: EventMetadata(
        event_type=NotificationEventType.REPO_CONNECTED.value,
        category=NotificationCategory.REPOSITORY,
        default_severity=NotificationSeverity.LOW,
        default_source_module=NotificationSourceModule.WEBHOOK_LISTENER,
        display_title="Repository Successfully Connected",
    ),
    NotificationEventType.REPO_DISCONNECTED.value: EventMetadata(
        event_type=NotificationEventType.REPO_DISCONNECTED.value,
        category=NotificationCategory.REPOSITORY,
        default_severity=NotificationSeverity.MEDIUM,
        default_source_module=NotificationSourceModule.WEBHOOK_LISTENER,
        display_title="Repository Disconnected",
    ),
    NotificationEventType.APP_INSTALLED.value: EventMetadata(
        event_type=NotificationEventType.APP_INSTALLED.value,
        category=NotificationCategory.REPOSITORY,
        default_severity=NotificationSeverity.LOW,
        default_source_module=NotificationSourceModule.WEBHOOK_LISTENER,
        display_title="GitHub App Installation Configured",
    ),
    NotificationEventType.APP_UNINSTALLED.value: EventMetadata(
        event_type=NotificationEventType.APP_UNINSTALLED.value,
        category=NotificationCategory.REPOSITORY,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.WEBHOOK_LISTENER,
        display_title="GitHub App Uninstalled",
    ),
    NotificationEventType.SYNC_COMPLETED.value: EventMetadata(
        event_type=NotificationEventType.SYNC_COMPLETED.value,
        category=NotificationCategory.REPOSITORY,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.WEBHOOK_LISTENER,
        display_title="Repository Synchronization Completed",
    ),
    NotificationEventType.SYNC_FAILED.value: EventMetadata(
        event_type=NotificationEventType.SYNC_FAILED.value,
        category=NotificationCategory.REPOSITORY,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.WEBHOOK_LISTENER,
        display_title="Repository Synchronization Failed",
    ),
    NotificationEventType.WEBHOOK_FAILED.value: EventMetadata(
        event_type=NotificationEventType.WEBHOOK_FAILED.value,
        category=NotificationCategory.REPOSITORY,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.WEBHOOK_LISTENER,
        display_title="Webhook Verification or Delivery Failed",
    ),
    # AI Engine
    NotificationEventType.PROVIDER_FAILED.value: EventMetadata(
        event_type=NotificationEventType.PROVIDER_FAILED.value,
        category=NotificationCategory.AI_ENGINE,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.AI_MANAGER,
        display_title="AI Provider Health Check Failed",
    ),
    NotificationEventType.PROVIDER_RECOVERED.value: EventMetadata(
        event_type=NotificationEventType.PROVIDER_RECOVERED.value,
        category=NotificationCategory.AI_ENGINE,
        default_severity=NotificationSeverity.LOW,
        default_source_module=NotificationSourceModule.AI_MANAGER,
        display_title="AI Provider Health Restored",
    ),
    NotificationEventType.QUOTA_EXCEEDED.value: EventMetadata(
        event_type=NotificationEventType.QUOTA_EXCEEDED.value,
        category=NotificationCategory.AI_ENGINE,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.AI_MANAGER,
        display_title="AI Provider API Quota Exceeded",
    ),
    NotificationEventType.RATE_LIMITED.value: EventMetadata(
        event_type=NotificationEventType.RATE_LIMITED.value,
        category=NotificationCategory.AI_ENGINE,
        default_severity=NotificationSeverity.MEDIUM,
        default_source_module=NotificationSourceModule.AI_MANAGER,
        display_title="AI Provider Rate Limit Reached",
    ),
    NotificationEventType.MODEL_SWITCHED.value: EventMetadata(
        event_type=NotificationEventType.MODEL_SWITCHED.value,
        category=NotificationCategory.AI_ENGINE,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.AI_MANAGER,
        display_title="AI Engine Fallback Model Activated",
    ),
    # System
    NotificationEventType.WORKER_UNAVAILABLE.value: EventMetadata(
        event_type=NotificationEventType.WORKER_UNAVAILABLE.value,
        category=NotificationCategory.SYSTEM,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.SYSTEM,
        display_title="Review Worker Pool Unavailable",
    ),
    NotificationEventType.DB_DEGRADATION.value: EventMetadata(
        event_type=NotificationEventType.DB_DEGRADATION.value,
        category=NotificationCategory.SYSTEM,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.SYSTEM,
        display_title="Database Latency Degradation Detected",
    ),
    NotificationEventType.MAINTENANCE.value: EventMetadata(
        event_type=NotificationEventType.MAINTENANCE.value,
        category=NotificationCategory.SYSTEM,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.SYSTEM,
        display_title="Scheduled System Maintenance",
    ),
    # Account
    NotificationEventType.GITHUB_LINKED.value: EventMetadata(
        event_type=NotificationEventType.GITHUB_LINKED.value,
        category=NotificationCategory.ACCOUNT,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.ACCOUNT,
        display_title="GitHub Account Successfully Connected",
    ),
    NotificationEventType.PREFERENCES_UPDATED.value: EventMetadata(
        event_type=NotificationEventType.PREFERENCES_UPDATED.value,
        category=NotificationCategory.ACCOUNT,
        default_severity=NotificationSeverity.INFO,
        default_source_module=NotificationSourceModule.ACCOUNT,
        display_title="Notification Preferences Updated",
    ),
    NotificationEventType.SECURITY_ALERT.value: EventMetadata(
        event_type=NotificationEventType.SECURITY_ALERT.value,
        category=NotificationCategory.ACCOUNT,
        default_severity=NotificationSeverity.HIGH,
        default_source_module=NotificationSourceModule.ACCOUNT,
        display_title="Account Security Alert",
    ),
}


def validate_event_type(event_type: str) -> bool:
    """Validate whether an event_type string is registered in the event catalog."""
    return event_type in EVENT_CATALOG_REGISTRY


def get_event_metadata(event_type: str) -> Optional[EventMetadata]:
    """Retrieve canonical metadata for a domain event."""
    return EVENT_CATALOG_REGISTRY.get(event_type)
