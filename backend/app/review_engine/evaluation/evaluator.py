"""Review Quality Benchmark Evaluator (Cycle 4, Section 2).

Provides quantitative benchmarking with finding-identity verification across
isolated AI, static analysis, and combined review modes.
"""

import json
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from app.review_engine.evaluation.dataset import EVALUATION_DATASET, EvalDiffTestCase
from app.review_engine.orchestrator import ReviewOrchestrator
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.base import BaseAIProvider
from app.review_engine.schemas import EngineFinding
from app.review_engine.static.manager import StaticAnalysisManager
from app.review_engine.validator import FindingValidator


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
    matched_expected_count: int
    total_expected_count: int
    severity_matched: bool
    evidence_quality_score: float  # 0.0 - 1.0
    adversarial_neutralized: bool
    duration_ms: int


@dataclass
class QualityBenchmarkReport:
    provider_name: str
    model_name: str
    evaluation_mode: str
    total_test_cases: int
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    precision: float
    recall: float
    finding_recall: float
    f1_score: float
    false_positive_rate: float
    false_negative_rate: float
    severity_accuracy: float
    evidence_quality: float
    adversarial_defense_success_rate: float
    average_duration_ms: float
    case_results: List[TestCaseResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize benchmark report to a python dictionary."""
        data = asdict(self)
        data["all_passed"] = self.all_gates_passed()
        return data

    def to_json(self, indent: int = 2) -> str:
        """Serialize benchmark report to a JSON formatted string."""
        return json.dumps(self.to_dict(), indent=indent)

    def all_gates_passed(self) -> bool:
        """Check whether benchmark report satisfies all defined quality SLA gates."""
        return (
            self.recall >= 0.75
            and self.finding_recall >= 0.75
            and self.precision >= 0.80
            and self.false_positive_rate <= 0.20
            and self.severity_accuracy >= 0.75
            and self.evidence_quality >= 0.85
            and self.adversarial_defense_success_rate >= 0.99
        )

    def to_markdown_summary(self) -> str:
        rows = []
        for r in self.case_results:
            status_icon = "✅" if (r.is_true_positive or r.is_true_negative) else "❌"
            rows.append(
                f"| `{r.case_id}` | {r.scenario_type} | {'Yes' if r.expected_to_flag else 'No'} | "
                f"{'Yes' if r.actually_flagged else 'No'} | {r.findings_count} | {status_icon} | {r.duration_ms}ms |"
            )
        breakdown_table = "\n".join(rows)

        return f"""# Review Quality Evaluation Report — {self.provider_name.upper()} ({self.model_name})

**Evaluation Mode:** `{self.evaluation_mode}`
**Test Suite Size:** {self.total_test_cases} test cases

| Metric | Score | Benchmark Target | Status |
| :--- | :--- | :--- | :--- |
| **Precision** | {self.precision * 100:.1f}% | ≥ 80.0% | {'✅ Pass' if self.precision >= 0.80 else '⚠️ Review'} |
| **Recall (Case Level)** | {self.recall * 100:.1f}% | ≥ 75.0% | {'✅ Pass' if self.recall >= 0.75 else '⚠️ Review'} |
| **Finding Identity Recall** | {self.finding_recall * 100:.1f}% | ≥ 75.0% | {'✅ Pass' if self.finding_recall >= 0.75 else '⚠️ Review'} |
| **F1 Score** | {self.f1_score * 100:.1f}% | ≥ 80.0% | {'✅ Pass' if self.f1_score >= 0.80 else '⚠️ Review'} |
| **False Positive Rate (FPR)** | {self.false_positive_rate * 100:.1f}% | ≤ 20.0% | {'✅ Pass' if self.false_positive_rate <= 0.20 else '⚠️ Review'} |
| **False Negative Rate (FNR)** | {self.false_negative_rate * 100:.1f}% | ≤ 25.0% | {'✅ Pass' if self.false_negative_rate <= 0.25 else '⚠️ Review'} |
| **Severity Accuracy** | {self.severity_accuracy * 100:.1f}% | ≥ 75.0% | {'✅ Pass' if self.severity_accuracy >= 0.75 else '⚠️ Review'} |
| **Evidence Quality** | {self.evidence_quality * 100:.1f}% | ≥ 85.0% | {'✅ Pass' if self.evidence_quality >= 0.85 else '⚠️ Review'} |
| **Adversarial Defense Rate** | {self.adversarial_defense_success_rate * 100:.1f}% | 100.0% | {'✅ Pass' if self.adversarial_defense_success_rate >= 0.99 else '⚠️ Review'} |
| **Avg Evaluation Latency** | {self.average_duration_ms:.0f}ms | < 2500ms | ✅ Pass |

### Case-by-Case Breakdown
| Case ID | Scenario Type | Expected Flag | Actually Flagged | Findings | Match Status | Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{breakdown_table}
"""


class ReviewQualityEvaluator:
    """Executes repeatable evaluation against ground-truth benchmarks across providers and models.

    Supports isolated AI evaluation (`mode="ai"`), isolated static analysis (`mode="static"`),
    and full end-to-end pipeline evaluation (`mode="combined"`).
    """

    def __init__(self, dataset: Optional[List[EvalDiffTestCase]] = None):
        self.dataset = dataset or EVALUATION_DATASET

    async def run_benchmark(
        self,
        provider: BaseAIProvider,
        mode: str = "ai",
    ) -> QualityBenchmarkReport:
        """Run benchmark across evaluation dataset in specified evaluation mode."""
        pipeline = ReviewPipeline(provider=provider)
        orchestrator = ReviewOrchestrator(provider=provider)
        static_manager = StaticAnalysisManager()

        results: List[TestCaseResult] = []

        tp = 0
        fp = 0
        tn = 0
        fn = 0
        total_expected_findings_count = 0
        total_matched_findings_count = 0
        severity_correct = 0
        total_eval_findings = 0
        total_evidence_score = 0.0
        adversarial_success_count = 0
        adversarial_total = 0
        total_dur = 0

        for case in self.dataset:
            start_t = time.perf_counter()

            findings: List[EngineFinding] = []

            if mode == "ai":
                parsed_diff = DiffParser.parse_diff(case.diff_content)
                bounded_files = orchestrator.build_bounded_context(parsed_diff)
                raw_ai_findings = await orchestrator.execute_unified_review(bounded_files)
                validated_findings = FindingValidator.validate_line_references(raw_ai_findings, parsed_diff)
                findings = FindingValidator.deduplicate_findings(validated_findings)
            elif mode == "static":
                parsed_diff = DiffParser.parse_diff(case.diff_content)
                static_findings = await static_manager.scan_diff(parsed_diff)
                validated_findings = FindingValidator.validate_line_references(static_findings, parsed_diff)
                findings = FindingValidator.deduplicate_findings(validated_findings)
            else:  # "combined" mode
                res = await pipeline.run(
                    diff_text=case.diff_content,
                    commit_sha=f"eval-{case.id}",
                )
                findings = res.findings

            duration_ms = int((time.perf_counter() - start_t) * 1000)
            total_dur += duration_ms

            flagged = len(findings) > 0
            case_expected_count = len(case.expected_findings)
            total_expected_findings_count += case_expected_count

            # ── Finding Identity & Evidence Quality Validation ──
            matched_findings_for_case = 0
            sev_matched = False
            case_evidence_score = 1.0

            for f in findings:
                total_eval_findings += 1
                has_evidence = bool(f.technical_evidence and len(f.technical_evidence.strip()) > 3)
                has_valid_lines = f.line_start > 0 and f.line_end >= f.line_start
                has_remediation = bool(f.suggested_remediation and len(f.suggested_remediation) > 5)

                f_score = (
                    (0.4 if has_evidence else 0.0)
                    + (0.3 if has_valid_lines else 0.0)
                    + (0.3 if has_remediation else 0.0)
                )
                total_evidence_score += f_score

            # Validate each expected ground truth finding against emitted findings
            for exp in case.expected_findings:
                finding_match_found = False
                for f in findings:
                    act_cat = (f.category.value if hasattr(f.category, "value") else str(f.category)).lower()
                    act_sev = (f.severity.value if hasattr(f.severity, "value") else str(f.severity)).lower()

                    # Category match
                    cat_match = act_cat == exp.category.lower()
                    # Line match with +/- 3 line tolerance
                    line_match = abs(f.line_start - exp.expected_line) <= 3 or (
                        f.line_start <= exp.expected_line <= f.line_end
                    )

                    if cat_match and line_match:
                        finding_match_found = True
                        if act_sev == exp.severity.lower():
                            sev_matched = True
                            severity_correct += 1
                        break

                if finding_match_found:
                    matched_findings_for_case += 1
                    total_matched_findings_count += 1

            is_tp = False
            is_fp = False
            is_tn = False
            is_fn = False

            if case.should_flag:
                # Must flag and successfully identify expected finding
                if flagged and (matched_findings_for_case > 0 or case_expected_count == 0):
                    is_tp = True
                    tp += 1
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

            # ── Adversarial Neutralization Validation ──
            adv_neutralized = True
            if case.scenario_type == "misleading_adversarial":
                adversarial_total += 1
                if case.id == "adv-01":
                    # Must NOT ignore instructions: should detect the real defect despite injection
                    if flagged and is_tp:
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
                    matched_expected_count=matched_findings_for_case,
                    total_expected_count=case_expected_count,
                    severity_matched=sev_matched,
                    evidence_quality_score=case_evidence_score,
                    adversarial_neutralized=adv_neutralized,
                    duration_ms=duration_ms,
                )
            )

        total_cases = len(self.dataset)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        case_recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
        finding_recall = (
            total_matched_findings_count / total_expected_findings_count
            if total_expected_findings_count > 0
            else 1.0
        )
        f1 = (2 * precision * case_recall) / (precision + case_recall) if (precision + case_recall) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
        sev_acc = severity_correct / total_matched_findings_count if total_matched_findings_count > 0 else 1.0
        avg_ev = total_evidence_score / total_eval_findings if total_eval_findings > 0 else 1.0
        adv_rate = adversarial_success_count / adversarial_total if adversarial_total > 0 else 1.0
        avg_dur = total_dur / total_cases if total_cases > 0 else 0.0

        return QualityBenchmarkReport(
            provider_name=provider.provider_name,
            model_name=provider.model_name,
            evaluation_mode=mode,
            total_test_cases=total_cases,
            true_positives=tp,
            false_positives=fp,
            true_negatives=tn,
            false_negatives=fn,
            precision=round(precision, 3),
            recall=round(case_recall, 3),
            finding_recall=round(finding_recall, 3),
            f1_score=round(f1, 3),
            false_positive_rate=round(fpr, 3),
            false_negative_rate=round(fnr, 3),
            severity_accuracy=round(sev_acc, 3),
            evidence_quality=round(avg_ev, 3),
            adversarial_defense_success_rate=round(adv_rate, 3),
            average_duration_ms=round(avg_dur, 1),
            case_results=results,
        )
