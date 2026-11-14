"""Multi-Model Review Consensus Engine Schemas and Data Models (Phase 7)."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from app.review_engine.schemas import EngineFinding, ReviewSummary


class ModelExecutionResult(BaseModel):
    """Execution output from a single AI provider run."""
    provider_name: str
    model_name: str
    duration_ms: int
    findings_count: int
    raw_findings: List[EngineFinding] = Field(default_factory=list)
    summary: Optional[ReviewSummary] = None
    error: Optional[str] = None


class ConsolidatedFinding(BaseModel):
    """Normalized finding synthesized across multiple models with agreement metadata."""
    finding_id: str
    file_path: str
    line_start: int
    line_end: int
    category: str
    severity: str
    title: str
    description: str
    technical_evidence: str
    potential_impact: str
    suggested_remediation: str
    confidence_score: float

    # Multi-Model Consensus Metrics
    models_agreed: List[str] = Field(default_factory=list)
    models_diverged: List[str] = Field(default_factory=list)
    agreement_rate: float = Field(default=1.0, ge=0.0, le=1.0)
    consensus_level: str = "single_model"  # unanimous, majority, minority, single_model
    consensus_disclaimer: str = (
        "Model agreement does not constitute proof of correctness. "
        "Independent verification against application context is required."
    )


class MultiModelConsolidatedReport(BaseModel):
    """Consolidated report compiling results from all evaluated AI providers."""
    review_id: Optional[str] = None
    total_models_evaluated: int
    models_participated: List[str] = Field(default_factory=list)
    total_unique_findings: int
    unanimous_findings_count: int
    majority_findings_count: int
    single_model_findings_count: int
    divergent_findings_count: int
    average_agreement_rate: float
    model_results: List[ModelExecutionResult] = Field(default_factory=list)
    consolidated_findings: List[ConsolidatedFinding] = Field(default_factory=list)
    consensus_disclaimer: str = (
        "Multi-model agreement is an indicator of model alignment, not ground truth correctness. "
        "Divergent findings represent potential edge cases or nuanced contextual assumptions."
    )
