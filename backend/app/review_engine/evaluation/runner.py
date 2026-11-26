"""CLI Runner for Review Quality Benchmarking.

Usage:
    python -m app.review_engine.evaluation.runner [--provider mock] [--model NAME] [--mode ai|static|combined]
        [--output-json PATH] [--output-md PATH] [--persist]

``--persist`` stores the run in ``ai_benchmark_runs`` (and its AI calls in ``ai_call_events``)
so the AI usage dashboard can compare benchmark quality with production findings (Issue #117).
"""

import argparse
import asyncio
import os
import sys
import uuid
from pathlib import Path
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_benchmark_run import AIBenchmarkRun
from app.review_engine.evaluation.dataset import DATASET_VERSION, EVALUATION_DATASET
from app.review_engine.evaluation.evaluator import QualityBenchmarkReport, ReviewQualityEvaluator
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.telemetry import OP_BENCHMARK, AICallScope, ai_call_scope, persist_ai_calls


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="REVORA Review Quality Benchmark CLI",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--provider",
        type=str,
        default="mock",
        help="Provider name to evaluate (mock, openai, anthropic, gemini, groq, ollama)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Model name to evaluate (defaults to the provider's configured model)",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Store the run and its AI call telemetry in the database (needs DATABASE_URL)",
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=["ai", "static", "combined"],
        default="ai",
        help="Evaluation mode (ai=AI only, static=Static analysis only, combined=Full pipeline)",
    )
    parser.add_argument(
        "--output-json",
        type=str,
        default="",
        help="Path to export machine-readable JSON report",
    )
    parser.add_argument(
        "--output-md",
        type=str,
        default="",
        help="Path to export Markdown report",
    )
    return parser.parse_args()


async def persist_benchmark_run(
    session: AsyncSession,
    report: QualityBenchmarkReport,
    scope: AICallScope,
    run_id: str,
) -> AIBenchmarkRun:
    """Store one benchmark run and the AI calls it made (Issue #117)."""
    tokens_in, tokens_out, cost, _latency = scope.totals()
    has_usage = any(r.input_tokens is not None or r.output_tokens is not None for r in scope.records)
    row = AIBenchmarkRun(
        id=run_id,
        provider=report.provider_name[:50],
        model=report.model_name[:100],
        mode=report.evaluation_mode[:16],
        dataset_version=DATASET_VERSION,
        case_count=report.total_test_cases,
        precision=report.precision,
        recall=report.recall,
        f1_score=report.f1_score,
        false_positive_rate=report.false_positive_rate,
        passed_gates=report.all_gates_passed(),
        total_input_tokens=tokens_in if has_usage else None,
        total_output_tokens=tokens_out if has_usage else None,
        total_cost_usd=cost,
        avg_latency_ms=int(round(report.average_duration_ms)),
        git_sha=(os.environ.get("GIT_SHA") or "")[:64] or None,
    )
    session.add(row)
    await session.commit()
    await persist_ai_calls(session, scope)
    return row


async def run_evaluation(
    provider_name: str = "mock",
    mode: str = "ai",
    output_json: str = "",
    output_md: str = "",
    model_name: Optional[str] = None,
    persist: bool = False,
) -> QualityBenchmarkReport:
    # Resolve exactly the requested provider; an unknown name raises instead of silently
    # benchmarking whatever AI_PROVIDER happens to be configured.
    provider = get_ai_provider(provider_name=provider_name, model_name=model_name)

    run_id = str(uuid.uuid4())
    evaluator = ReviewQualityEvaluator(dataset=EVALUATION_DATASET)
    async with ai_call_scope(OP_BENCHMARK, benchmark_run_id=run_id) as scope:
        report = await evaluator.run_benchmark(provider=provider, mode=mode)

    if persist:
        from app.core.database import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            await persist_benchmark_run(session, report, scope, run_id)

    if output_json:
        out_p = Path(output_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(report.to_json(), encoding="utf-8")  # noqa: ASYNC240

    if output_md:
        out_md = Path(output_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(report.to_markdown_summary(), encoding="utf-8")  # noqa: ASYNC240

    return report


async def run_cli() -> int:
    args = parse_args()

    print("Running REVORA Review Quality Benchmark...")
    print(f"Provider: {args.provider} | Model: {args.model or 'default'} | Mode: {args.mode}")
    print(f"Dataset: {len(EVALUATION_DATASET)} test cases\n")

    try:
        report = await run_evaluation(
            provider_name=args.provider,
            mode=args.mode,
            output_json=args.output_json,
            output_md=args.output_md,
            model_name=args.model,
            persist=args.persist,
        )
    except Exception as e:
        print(f"Error running benchmark: {e}", file=sys.stderr)
        return 1

    markdown_summary = report.to_markdown_summary()
    print(markdown_summary)

    if args.output_json:
        print(f"Machine-readable report written to {Path(args.output_json).resolve()}")  # noqa: ASYNC240

    if args.output_md:
        print(f"Markdown report written to {Path(args.output_md).resolve()}")  # noqa: ASYNC240

    if not report.all_gates_passed():
        print("❌ Quality benchmark gates failed!", file=sys.stderr)
        return 1

    print("✅ All benchmark SLA quality gates PASSED successfully!")
    return 0


def main():
    exit_code = asyncio.run(run_cli())
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
