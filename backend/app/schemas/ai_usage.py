"""AI usage, cost, latency and quality read models (Issue #117).

Costs are USD estimates from list prices. ``cost_usd`` is ``None`` when nothing in the
group could be priced, never 0, so an unknown model cannot pass for a free one; the
matching ``unpriced_calls`` count says how much spend the figure may be missing.

No field carries free text from a provider: prompts, responses and error messages are
never stored, only a category and HTTP status.
"""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class AIUsageTotals(BaseModel):
    calls: int
    successful_calls: int
    failed_calls: int
    skipped_calls: int
    cache_hits: int
    fallback_calls: int
    unpriced_calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: Optional[float] = None
    error_rate: Optional[float] = None
    fallback_rate: Optional[float] = None
    avg_latency_ms: Optional[int] = None
    p50_latency_ms: Optional[int] = None
    p95_latency_ms: Optional[int] = None


class AIModelUsage(BaseModel):
    provider: str
    model: str
    calls: int
    failed_calls: int
    fallback_calls: int
    unpriced_calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: Optional[float] = None
    error_rate: Optional[float] = None
    p95_latency_ms: Optional[int] = None


class AIOperationUsage(BaseModel):
    operation: str
    calls: int
    cost_usd: Optional[float] = None


class AIUsageDailyPoint(BaseModel):
    date: date
    calls: int
    cost_usd: Optional[float] = None


class AIUsageSummary(BaseModel):
    window_days: int
    window_start: datetime
    window_end: datetime
    totals: AIUsageTotals
    by_model: List[AIModelUsage]
    by_operation: List[AIOperationUsage]
    daily: List[AIUsageDailyPoint]


class AIReviewCost(BaseModel):
    review_id: str
    pull_request_id: Optional[str] = None
    pr_number: Optional[int] = None
    pr_title: Optional[str] = None
    repository_id: Optional[str] = None
    repository_name: Optional[str] = None
    first_call_at: datetime
    calls: int
    failed_calls: int
    fallback_calls: int
    unpriced_calls: int
    cost_usd: Optional[float] = None
    total_latency_ms: int


class AICallEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    operation: str
    provider: str
    model: str
    outcome: str
    error_category: Optional[str] = None
    http_status: Optional[int] = None
    cache_status: Optional[str] = None
    is_fallback: bool
    failover_position: Optional[int] = None
    job_attempt: Optional[int] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_usd: Optional[float] = None
    pricing_status: str
    latency_ms: int


class ReviewAIUsage(BaseModel):
    review_id: str
    totals: AIUsageTotals
    calls: List[AICallEventRead]
    truncated: bool = False


class AIBenchmarkSummary(BaseModel):
    run_id: str
    created_at: datetime
    dataset_version: str
    mode: str
    case_count: int
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    passed_gates: bool


class AIModelQuality(BaseModel):
    provider: str
    model: str
    # Production signal: findings this model produced in the organization and how reviewers triaged them.
    findings: int
    confirmed_findings: int
    dismissed_false_positives: int
    false_positive_rate: Optional[float] = None
    accuracy: Optional[float] = None
    # Cost and latency of review calls served by this model.
    review_calls: int
    reviews: int
    cost_usd: Optional[float] = None
    avg_cost_per_review_usd: Optional[float] = None
    p95_latency_ms: Optional[int] = None
    # Latest persisted benchmark run for this provider/model (global, not tenant data).
    benchmark: Optional[AIBenchmarkSummary] = None


class AIModelQualityReport(BaseModel):
    window_days: int
    models: List[AIModelQuality]
