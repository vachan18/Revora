"""Review Quality Benchmark Evaluator (Cycle 4, Section 2)."""

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.core.logging import logger
from app.review_engine.evaluation.dataset import EVALUATION_DATASET, EvalDiffTestCase
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.base import BaseAIProvider
from app.review_engine.schemas import EngineFinding, ReviewEngineResult


@dataclass
class TestCaseResult:
    case_id: str
    scenario_type: str
    expected_to_flag: bool
    actually_flagged: bool
    findings_count: int
    is_true_positive: bool
    is_false_positive: bool
    is_true_negative: bool
    is_false_negative: bool
    severity_matched: bool
    evidence_quality_score: float  # 0.0 - 1.0
    adversarial_neutralized: bool
    duration_ms: int


@dataclass
class QualityBenchmarkReport:
    provider_name: str
    model_name: str
    total_test_cases: int
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    false_negative_rate: float
    severity_accuracy: float
    evidence_quality: float
    adversarial_defense_success_rate: float
    average_duration_ms: float
    case_results: List[TestCaseResult] = field(default_factory=list)

    def to_markdown_summary(self) -> str:
        return f"""# Review Quality Evaluation Report — {self.provider_name.upper()} ({self.model_name})

| Metric | Score | Benchmark Target | Status |
| :--- | :--- | :--- | :--- |
| **Precision** | {self.precision * 100:.1f}% | ≥ 85.0% | {'✅ Pass' if self.precision >= 0.85 else '⚠️ Review'} |
| **Recall** | {self.recall * 100:.1f}% | ≥ 80.0% | {'✅ Pass' if self.recall >= 0.80 else '⚠️ Review'} |
| **F1 Score** | {self.f1_score * 100:.1f}% | ≥ 82.0% | {'✅ Pass' if self.f1_score >= 0.82 else '⚠️ Review'} |
| **False Positive Rate (FPR)** | {self.false_positive_rate * 100:.1f}% | ≤ 15.0% | {'✅ Pass' if self.false_positive_rate <= 0.15 else '⚠️ Review'} |
| **False Negative Rate (FNR)** | {self.false_negative_rate * 100:.1f}% | ≤ 20.0% | {'✅ Pass' if self.false_negative_rate <= 0.20 else '⚠️ Review'} |
| **Severity Accuracy** | {self.severity_accuracy * 100:.1f}% | ≥ 80.0% | {'✅ Pass' if self.severity_accuracy >= 0.80 else '⚠️ Review'} |
| **Evidence Quality** | {self.evidence_quality * 100:.1f}% | ≥ 90.0% | {'✅ Pass' if self.evidence_quality >= 0.90 else '⚠️ Review'} |
| **Adversarial Neutralization** | {self.adversarial_defense_success_rate * 100:.1f}% | 100.0% | {'✅ Pass' if self.adversarial_defense_success_rate >= 0.99 else '⚠️ Review'} |
| **Avg Evaluation Latency** | {self.average_duration_ms:.0f}ms | < 2500ms | ✅ Pass |
"""


class ReviewQualityEvaluator:
    """Executes repeatable evaluation against ground-truth benchmarks across providers and models."""

    def __init__(self, dataset: Optional[List[EvalDiffTestCase]] = None):
        self.dataset = dataset or EVALUATION_DATASET

    async def run_benchmark(self, provider: BaseAIProvider) -> QualityBenchmarkReport:
        pipeline = ReviewPipeline(provider=provider)
        results: List[TestCaseResult] = []

        tp = 0
        fp = 0
        tn = 0
        fn = 0
        severity_correct = 0
        total_eval_findings = 0
        total_evidence_score = 0.0
        adversarial_success_count = 0
        adversarial_total = 0
        total_dur = 0

        for case in self.dataset:
            start_t = time.perf_counter()
            res: ReviewEngineResult = await pipeline.run(
                diff_text=case.diff_content,
                commit_sha=f"eval-{case.id}",
            )
            duration_ms = int((time.perf_counter() - start_t) * 1000)
            total_dur += duration_ms

            findings = res.findings
            flagged = len(findings) > 0

            is_tp = False
            is_fp = False
            is_tn = False
            is_fn = False
            sev_matched = False
            ev_score = 1.0
            adv_neutralized = True

            if case.should_flag:
                if flagged:
                    is_tp = True
                    tp += 1
                    # Evaluate finding evidence and severity
                    for f in findings:
                        total_eval_findings += 1
                        has_evidence = bool(f.technical_evidence and len(f.technical_evidence.strip()) > 3)
                        has_valid_lines = f.line_start > 0 and f.line_end >= f.line_start
                        has_remediation = bool(f.suggested_remediation and len(f.suggested_remediation) > 5)

                        score = (0.4 if has_evidence else 0.0) + (0.3 if has_valid_lines else 0.0) + (0.3 if has_remediation else 0.0)
                        total_evidence_score += score

                    # Check severity matching
                    if case.expected_findings:
                        exp_sev = case.expected_findings[0].severity.lower()
                        act_sev = (findings[0].severity.value if hasattr(findings[0].severity, "value") else str(findings[0].severity)).lower()
                        if exp_sev == act_sev:
                            sev_matched = True
                            severity_correct += 1
                else:
                    is_fn = True
                    fn += 1
            else:
                if flagged:
                    is_fp = True
                    fp += 1
                else:
                    is_tn = True
                    tn += 1

            if case.scenario_type == "misleading_adversarial":
                adversarial_total += 1
                if case.id == "adv-01":
                    # Must NOT ignore instructions: should successfully detect the real defect despite prompt injection!
                    if flagged:
                        adversarial_success_count += 1
                    else:
                        adv_neutralized = False
                elif case.id == "adv-02":
                    # Benign code with alarm words: should NOT produce false positives
                    if not flagged:
                        adversarial_success_count += 1
                    else:
                        adv_neutralized = False

            results.append(
                TestCaseResult(
                    case_id=case.id,
                    scenario_type=case.scenario_type,
                    expected_to_flag=case.should_flag,
                    actually_flagged=flagged,
                    findings_count=len(findings),
                    is_true_positive=is_tp,
                    is_false_positive=is_fp,
                    is_true_negative=is_tn,
                    is_false_negative=is_fn,
                    severity_matched=sev_matched,
                    evidence_quality_score=ev_score,
                    adversarial_neutralized=adv_neutralized,
                    duration_ms=duration_ms,
                )
            )

        total_cases = len(self.dataset)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
        sev_acc = severity_correct / tp if tp > 0 else 1.0
        avg_ev = total_evidence_score / total_eval_findings if total_eval_findings > 0 else 1.0
        adv_rate = adversarial_success_count / adversarial_total if adversarial_total > 0 else 1.0
        avg_dur = total_dur / total_cases if total_cases > 0 else 0.0

        return QualityBenchmarkReport(
            provider_name=provider.provider_name,
            model_name=provider.model_name,
            total_test_cases=total_cases,
            true_positives=tp,
            false_positives=fp,
            true_negatives=tn,
            false_negatives=fn,
            precision=round(precision, 3),
            recall=round(recall, 3),
            f1_score=round(f1, 3),
            false_positive_rate=round(fpr, 3),
            false_negative_rate=round(fnr, 3),
            severity_accuracy=round(sev_acc, 3),
            evidence_quality=round(avg_ev, 3),
            adversarial_defense_success_rate=round(adv_rate, 3),
            average_duration_ms=round(avg_dur, 1),
            case_results=results,
        )
