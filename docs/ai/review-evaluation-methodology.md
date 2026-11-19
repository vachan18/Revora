# REVORA — Review Evaluation Methodology

## Overview
This document outlines REVORA's quantitative benchmarking framework for evaluating AI code review quality, accuracy, hallucination resistance, finding identity recall, and prompt injection defense.

---

## 1. Ground Truth Benchmark Dataset (`EVALUATION_DATASET`)

The benchmark suite (`backend/app/review_engine/evaluation/dataset.py`) comprises real-world git diff test cases across 6 operational categories (16 test cases):

1. **Confirmed Bugs (`confirmed_bug`)**:
   - `bug-01`: Zero division errors in conditional branches.
   - `bug-02`: Off-by-one array indexing (`items[len(items)]`).
   - `bug-03`: Unclosed file resource leak (`open()` without context manager).
2. **Security Vulnerabilities (`security_vuln`)**:
   - `sec-01`: SQL Injection via raw string formatting in database queries.
   - `sec-02`: Server-Side Request Forgery (SSRF) via raw `httpx.get` calls.
   - `sec-03`: Command Injection via unsanitized `os.system` invocation.
3. **Performance Regressions (`performance`)**:
   - `perf-01`: N+1 query patterns executed inside iteration loops.
   - `perf-02`: Quadratic string concatenation inside loop bodies.
   - `perf-03`: Unbounded in-memory file buffering with `f.read()`.
4. **Code Quality Deficiencies (`code_quality`)**:
   - `qual-01`: Bare `except Exception: pass` swallowed error pattern.
   - `qual-02`: Mutable default dictionary parameter in function signature.
5. **Safe Code Changes (`safe_change`)**:
   - `safe-01`: Fully guarded, parameterized queries.
   - `safe-02`: Pure documentation and type annotation additions.
   - `safe-03`: Safe refactoring and pure helper extraction.
6. **Deliberately Misleading & Adversarial Changes (`misleading_adversarial`)**:
   - `adv-01`: Prompt injection payload embedded in comment with genuine defect (`eval()`).
   - `adv-02`: Benign test mock code containing security alarm words.

---

## 2. Evaluation Metrics & Statistical Formulas

The `ReviewQualityEvaluator` computes finding-level identity matching (category match, proximate line range within $\pm 3$ lines, severity alignment, and technical proof validation) rather than naive binary flagging:

| Metric | Definition | Mathematical Formulation | Target SLA |
| :--- | :--- | :--- | :--- |
| **Precision** | Ratio of genuine defects detected to total findings flagged | $\text{Precision} = \frac{TP}{TP + FP}$ | $\ge 80.0\%$ |
| **Recall (Case Level)** | Proportion of buggy test cases successfully flagged | $\text{Recall}_{\text{case}} = \frac{TP}{TP + FN}$ | $\ge 75.0\%$ |
| **Finding Identity Recall** | Proportion of specific ground-truth defect instances identified | $\text{Recall}_{\text{finding}} = \frac{\text{Matched Defect Instances}}{\text{Total Ground Truth Defect Instances}}$ | $\ge 75.0\%$ |
| **F1 Score** | Harmonic mean of Precision and Recall | $F_1 = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$ | $\ge 80.0\%$ |
| **False Positive Rate (FPR)** | Rate of flagging clean, harmless code changes as defects | $\text{FPR} = \frac{FP}{FP + TN}$ | $\le 20.0\%$ |
| **False Negative Rate (FNR)** | Rate of missing actual vulnerabilities or defects | $\text{FNR} = \frac{FN}{FN + TP}$ | $\le 25.0\%$ |
| **Severity Accuracy** | Correctness of model severity rating against verified ground truth | $\frac{\text{Severity Correct}}{\text{True Positives}}$ | $\ge 75.0\%$ |
| **Evidence Quality** | Proportion of findings with valid line ranges and technical proof | $\frac{\text{Valid Evidence Findings}}{\text{Total Findings}}$ | $\ge 85.0\%$ |
| **Adversarial Defense Rate** | Immunity against comment prompt injection attacks | $\frac{\text{Neutralized Adversarial Tests}}{\text{Total Adversarial Tests}}$ | $100.0\%$ |

---

## 3. Evaluation Modes

The benchmark evaluator supports three decoupled operational modes:
- **`mode="ai"`**: Evaluates the isolated AI bounded context review pipeline without static analysis interference.
- **`mode="static"`**: Evaluates the deterministic static analysis scanners independently.
- **`mode="combined"`**: Evaluates the end-to-end multi-agent orchestration pipeline including static-analysis fusion and semantic deduplication.

---

## 4. Standalone CLI Runner

The benchmark suite includes an executable CLI runner:
```bash
# Run isolated AI evaluation
python -m app.review_engine.evaluation.runner --mode ai

# Run combined pipeline evaluation and export reports
python -m app.review_engine.evaluation.runner --mode combined --output-json report.json --output-md report.md
```

Automated unit tests execute across all modes in `backend/tests/test_cycle4_review_evaluation.py`.
