"""Developer Intelligence & Verified Review Analytics Schemas (Phase 7.7)."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class HotspotFile(BaseModel):
    file_path: str
    findings_count: int
    critical_count: int


class RecurringIssue(BaseModel):
    issue_type: str  # Rule ID or CWE
    title: str
    count: int
    category: str


class ModelTelemetry(BaseModel):
    provider_name: str
    total_reviews: int
    total_findings_generated: int
    confirmed_findings: int
    dismissed_false_positives: int
    labeled_outcomes_count: int
    false_positive_rate: Optional[float] = None  # None if 0 labeled outcomes
    empirical_accuracy: Optional[float] = None   # None if 0 labeled outcomes


class DeveloperIntelligenceReport(BaseModel):
    repository_id: str
    total_reviews_analyzed: int
    average_review_turnaround_seconds: float
    hotspot_files: List[HotspotFile] = Field(default_factory=list)
    recurring_issues: List[RecurringIssue] = Field(default_factory=list)
    severity_breakdown: Dict[str, int] = Field(default_factory=dict)
    security_findings_total: int
    
    # Ground-truth accuracy derived strictly from user-labeled outcomes
    total_labeled_findings: int
    overall_false_positive_rate: Optional[float] = None
    model_performance: List[ModelTelemetry] = Field(default_factory=list)
    accuracy_methodology_note: str = (
        "Accuracy and false-positive metrics are derived strictly from user-labeled outcomes "
        "(confirmed vs dismissed false positives). No simulated or unverified scores are utilized."
    )
