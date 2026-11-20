"""Multi-Model Review Orchestration and Consensus Engine (Phase 7)."""

import asyncio
import time
import uuid
from typing import List, Optional, Tuple

from app.core.logging import logger
from app.review_engine.multi_model.schemas import (
    ConsolidatedFinding,
    ModelExecutionResult,
    MultiModelConsolidatedReport,
)
from app.review_engine.orchestrator import ReviewOrchestrator
from app.review_engine.providers.base import BaseAIProvider
from app.review_engine.schemas import EngineFinding, ParsedFileDiff


class ConsensusEngine:
    """Compares, deduplicates, and synthesizes findings from multiple AI models."""

    @staticmethod
    def _is_similar_finding(f1: EngineFinding, f2: EngineFinding) -> bool:
        """Evaluate if two findings from different models reference the same underlying issue using semantic similarity."""
        try:
            from app.review_engine.deduplication import SemanticDeduplicator
            is_sim, _ = SemanticDeduplicator.are_semantically_similar(f1, f2, threshold=0.82)
            if is_sim:
                return True
        except Exception:  # noqa: S110
            pass

        if f1.file_path != f2.file_path:
            return False

        # Line overlap check
        overlap = max(0, min(f1.line_end, f2.line_end) - max(f1.line_start, f2.line_start) + 1)
        if overlap == 0 and abs(f1.line_start - f2.line_start) > 2:
            return False

        # Category or Title similarity check
        same_category = f1.category == f2.category
        title_words_1 = set(f1.title.lower().split())
        title_words_2 = set(f2.title.lower().split())
        shared_words = title_words_1.intersection(title_words_2)

        return same_category or len(shared_words) >= 2

    @classmethod
    def consolidate_findings(
        cls,
        model_results: List[ModelExecutionResult],
    ) -> List[ConsolidatedFinding]:
        """Group, deduplicate, and calculate agreement metrics across model findings."""
        if not model_results:
            return []

        all_models = [r.provider_name for r in model_results if not r.error]
        total_models_count = len(all_models)
        if total_models_count == 0:
            return []

        # List of clusters: each cluster has list of (model_name, EngineFinding)
        clusters: List[List[Tuple[str, EngineFinding]]] = []

        for model_res in model_results:
            if model_res.error:
                continue
            model_name = model_res.provider_name
            for finding in model_res.raw_findings:
                matched_cluster = None
                for cluster in clusters:
                    # Compare with existing findings in the cluster
                    if any(cls._is_similar_finding(finding, existing_f) for _, existing_f in cluster):
                        matched_cluster = cluster
                        break

                if matched_cluster is not None:
                    matched_cluster.append((model_name, finding))
                else:
                    clusters.append([(model_name, finding)])

        consolidated: List[ConsolidatedFinding] = []

        for cluster in clusters:
            models_in_cluster = list({m for m, _ in cluster})
            models_diverged = [m for m in all_models if m not in models_in_cluster]
            agreement_rate = len(models_in_cluster) / total_models_count

            # Determine consensus level
            if total_models_count == 1:
                consensus_level = "single_model"
            elif len(models_in_cluster) == total_models_count:
                consensus_level = "unanimous"
            elif len(models_in_cluster) > total_models_count / 2:
                consensus_level = "majority"
            elif len(models_in_cluster) == 1:
                consensus_level = "single_model"
            else:
                consensus_level = "minority"

            # Select primary finding representation (prefer highest confidence or most descriptive)
            cluster_sorted = sorted(cluster, key=lambda item: item[1].confidence_score, reverse=True)
            primary_model, primary_finding = cluster_sorted[0]

            # Average confidence score across agreeing models
            avg_confidence = sum(f.confidence_score for _, f in cluster) / len(cluster)

            consolidated.append(
                ConsolidatedFinding(
                    finding_id=primary_finding.finding_id or f"cf-{uuid.uuid4().hex[:8]}",
                    file_path=primary_finding.file_path,
                    line_start=primary_finding.line_start,
                    line_end=primary_finding.line_end,
                    category=primary_finding.category.value if hasattr(primary_finding.category, "value") else str(primary_finding.category),
                    severity=primary_finding.severity.value if hasattr(primary_finding.severity, "value") else str(primary_finding.severity),
                    title=primary_finding.title,
                    description=primary_finding.description,
                    technical_evidence=primary_finding.technical_evidence,
                    potential_impact=primary_finding.potential_impact,
                    suggested_remediation=primary_finding.suggested_remediation,
                    confidence_score=round(avg_confidence, 2),
                    models_agreed=models_in_cluster,
                    models_diverged=models_diverged,
                    agreement_rate=round(agreement_rate, 2),
                    consensus_level=consensus_level,
                )
            )

        return consolidated


class MultiModelReviewEngine:
    """Orchestrates execution of multiple AI models concurrently and generates consolidated consensus reports."""

    def __init__(self, providers: Optional[List[BaseAIProvider]] = None):
        self.providers = providers or []

    async def execute_multi_model_review(
        self,
        bounded_files: List[ParsedFileDiff],
        review_id: Optional[str] = None,
    ) -> MultiModelConsolidatedReport:
        """Run all configured AI providers concurrently against the review context."""
        if not self.providers:
            raise ValueError("No AI providers configured for multi-model review.")

        async def _run_single_provider(provider: BaseAIProvider) -> ModelExecutionResult:
            p_start = time.perf_counter()
            p_name = provider.provider_name
            try:
                orchestrator = ReviewOrchestrator(provider)
                findings = await orchestrator.execute_unified_review(bounded_files)
                duration = int((time.perf_counter() - p_start) * 1000)
                return ModelExecutionResult(
                    provider_name=p_name,
                    model_name=provider.model_name,
                    duration_ms=duration,
                    findings_count=len(findings),
                    raw_findings=findings,
                )
            except Exception as e:
                duration = int((time.perf_counter() - p_start) * 1000)
                logger.error(f"Error executing provider {p_name} in multi-model run: {e}")
                return ModelExecutionResult(
                    provider_name=p_name,
                    model_name=provider.model_name,
                    duration_ms=duration,
                    findings_count=0,
                    raw_findings=[],
                    error=str(e),
                )

        tasks = [_run_single_provider(p) for p in self.providers]
        model_results = await asyncio.gather(*tasks)

        # Consolidate findings across all successful model outputs
        consolidated = ConsensusEngine.consolidate_findings(list(model_results))

        unanimous_count = sum(1 for c in consolidated if c.consensus_level == "unanimous")
        majority_count = sum(1 for c in consolidated if c.consensus_level == "majority")
        single_count = sum(1 for c in consolidated if c.consensus_level == "single_model")
        divergent_count = sum(1 for c in consolidated if c.consensus_level in ("minority", "single_model"))

        avg_agreement = (
            sum(c.agreement_rate for c in consolidated) / len(consolidated)
            if consolidated else 1.0
        )

        return MultiModelConsolidatedReport(
            review_id=review_id,
            total_models_evaluated=len(self.providers),
            models_participated=[p.provider_name for p in self.providers],
            total_unique_findings=len(consolidated),
            unanimous_findings_count=unanimous_count,
            majority_findings_count=majority_count,
            single_model_findings_count=single_count,
            divergent_findings_count=divergent_count,
            average_agreement_rate=round(avg_agreement, 2),
            model_results=list(model_results),
            consolidated_findings=consolidated,
        )
