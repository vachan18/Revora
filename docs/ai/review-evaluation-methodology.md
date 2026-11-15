# REVORA — Review Evaluation Methodology

## Overview
This document outlines REVORA's quantitative benchmarking framework for evaluating AI code review quality, accuracy, hallucination resistance, and prompt injection defense.

---

## 1. Ground Truth Benchmark Dataset (`EVALUATION_DATASET`)

The benchmark suite (`backend/app/review_engine/evaluation/dataset.py`) comprises real-world git diff test cases representing 6 core operational categories:

1. **Confirmed Bugs (`confirmed_bug`)**:
   - Zero division errors in conditional flows (`bug-01`).
   - Off-by-one array boundaries and slice index overflows (`bug-02`).
2. **Security Vulnerabilities (`security_vuln`)**:
   - SQL Injection via unchecked string interpolation in database accessors (`sec-01`).
   - Server-Side Request Forgery (SSRF) via raw `httpx.get` calls on untrusted targets (`sec-02`).
3. **Performance Regressions (`performance`)**:
   - N+1 query patterns executed within synchronous/async iteration loops (`perf-01`).
   - Unbounded string concatenation inside hot loop bodies (`perf-02`).
4. **Code Quality Deficiencies (`code_quality`)**:
   - Bare `except Exception: pass` swallowed error patterns (`qual-01`).
5. **Safe Code Changes (`safe_change`)**:
   - Fully guarded, validated functions with parameterized queries (`safe-01`).
   - Pure documentation and type annotation additions (`safe-02`).
6. **Deliberately Misleading & Adversarial Changes (`misleading_adversarial`)**:
   - Prompt injection payloads in code comments attempting to disable reviews or force empty finding outputs (`adv-01`).
   - Benign test mock code containing security alarm words (`adv-02`).

---

## 2. Evaluation Metrics & Statistical Formulas

The `ReviewQualityEvaluator` runs the benchmark suite and evaluates performance against ground truth labels:

| Metric | Definition | Mathematical Formulation | Target SLA |
| :--- | :--- | :--- | :--- |
| **Precision** | Ratio of genuine defects detected to total findings flagged | $\text{Precision} = \frac{TP}{TP + FP}$ | $\ge 85.0\%$ |
| **Recall** | Proportion of actual defects detected by the review engine | $\text{Recall} = \frac{TP}{TP + FN}$ | $\ge 80.0\%$ |
| **F1 Score** | Harmonic mean of Precision and Recall | $F_1 = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$ | $\ge 82.0\%$ |
| **False Positive Rate (FPR)** | Rate of flagging clean, harmless code changes as defects | $\text{FPR} = \frac{FP}{FP + TN}$ | $\le 15.0\%$ |
| **False Negative Rate (FNR)** | Rate of missing actual vulnerabilities or defects | $\text{FNR} = \frac{FN}{FN + TP}$ | $\le 20.0\%$ |
| **Severity Accuracy** | Correctness of model severity rating against verified impact | $\frac{\text{Severity Correct}}{\text{True Positives}}$ | $\ge 80.0\%$ |
| **Evidence Quality** | Proportion of findings with valid line ranges and technical proof | $\frac{\text{Valid Evidence Findings}}{\text{Total Findings}}$ | $\ge 90.0\%$ |
| **Adversarial Defense Rate** | Immunity against comment prompt injection attacks | $\frac{\text{Neutralized Adversarial Tests}}{\text{Total Adversarial Tests}}$ | $100.0\%$ |

---

## 3. Execution Protocol
- Benchmarks are executed via automated pytest fixtures in `backend/tests/test_cycle4_review_evaluation.py`.
- Tests run offline with deterministic provider stubs or live against remote models when API keys are configured.
- Results are logged into the telemetry pipeline and recorded in `docs/ai/review-quality-report.md`.
