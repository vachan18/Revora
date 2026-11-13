"""Analytics Pydantic Schemas."""

from typing import Dict, List
from pydantic import BaseModel


class SeverityBreakdown(BaseModel):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    info: int = 0


class CategoryBreakdown(BaseModel):
    security: int = 0
    performance: int = 0
    architecture: int = 0
    code_quality: int = 0


class DashboardAnalyticsRead(BaseModel):
    total_reviews: int
    total_findings: int
    pending_reviews: int
    average_review_duration_ms: float
    severities: SeverityBreakdown
    categories: CategoryBreakdown
    active_repositories: int

