"""Pydantic Schemas for REVORA AI Review Engine."""

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ReviewCategory(str, Enum):
    BUG = "bug"
    SECURITY = "security"
    PERFORMANCE = "performance"
    CODE_QUALITY = "code_quality"
    BEST_PRACTICE = "best_practice"


class SecurityCategory(str, Enum):
    INJECTION = "injection"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    CRYPTOGRAPHY = "cryptography"
    SENSITIVE_DATA = "sensitive_data"
    UNSAFE_DEPENDENCIES = "unsafe_dependencies"
    INSECURE_CONFIGURATION = "insecure_configuration"
    CROSS_SITE_SCRIPTING = "cross_site_scripting"
    DANGEROUS_APIS = "dangerous_apis"
    CODE_QUALITY = "code_quality"


class FindingStatus(str, Enum):
    OPEN = "open"
    CONFIRMED = "confirmed"
    DISMISSED_FALSE_POSITIVE = "dismissed_false_positive"
    RESOLVED = "resolved"
    PROVISIONAL = "provisional"


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ValidationStatus(str, Enum):
    VALIDATED = "validated"
    REJECTED = "rejected"
    PROVISIONAL = "provisional"


class EngineFinding(BaseModel):
    finding_id: Optional[str] = None
    category: ReviewCategory
    severity: Severity
    file_path: str
    line_start: int
    line_end: int
    title: str = Field(..., max_length=255)
    description: str
    technical_evidence: str
    potential_impact: str
    suggested_remediation: str
    confidence_score: float = Field(default=0.85, ge=0.0, le=1.0)
    validation_status: ValidationStatus = ValidationStatus.VALIDATED
    remediation_snippet: Optional[str] = None
    source: str = "static"
    rule_id: Optional[str] = None
    cwe_id: Optional[str] = None
    owasp_category: Optional[str] = None
    security_category: Optional[SecurityCategory] = None
    finding_status: FindingStatus = FindingStatus.OPEN
    dismissal_reason: Optional[str] = None
    is_false_positive: bool = False
    context_details: Optional[dict] = None
    # Stable identity across pushes (Issue #115); populated by the pipeline and reconciler.
    fingerprint: Optional[str] = None
    anchor_hash: Optional[str] = None
    identity_id: Optional[str] = None
    occurrence_state: Optional[str] = None  # new, recurring, reopened, suppressed
    # Provider/model that produced this finding when it came from the AI path (Issue #117).
    ai_provider: Optional[str] = None
    ai_model: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)


class DiffHunk(BaseModel):
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    header: str
    content: str
    changed_line_numbers: List[int] = Field(default_factory=list)


class ParsedFileDiff(BaseModel):
    file_path: str
    old_path: Optional[str] = None
    status: str = "modified"  # added, modified, deleted
    language: str = "unknown"
    hunks: List[DiffHunk] = Field(default_factory=list)
    additions: int = 0
    deletions: int = 0
    all_changed_lines: List[int] = Field(default_factory=list)


class ParsedDiff(BaseModel):
    files: List[ParsedFileDiff] = Field(default_factory=list)
    total_additions: int = 0
    total_deletions: int = 0


class ReviewSummary(BaseModel):
    total_findings: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    info_count: int = 0
    conclusion: str = "approved"  # approved, changes_requested, comment
    summary_markdown: str = ""
    duration_ms: int = 0
    provider_used: str = "mock"
    model_used: str = "mock-v1"


class ReviewEngineResult(BaseModel):
    review_id: Optional[str] = None
    commit_sha: str
    findings: List[EngineFinding] = Field(default_factory=list)
    summary: ReviewSummary
