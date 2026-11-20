"""CLI Runner for Review Quality Benchmarking.

Usage:
    python -m app.review_engine.evaluation.runner [--provider mock] [--mode ai|static|combined] [--output-json PATH] [--output-md PATH]
"""

import argparse
import asyncio
import sys
from pathlib import Path

from app.review_engine.evaluation.dataset import EVALUATION_DATASET
from app.review_engine.evaluation.evaluator import QualityBenchmarkReport, ReviewQualityEvaluator
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.providers.mock_provider import MockAIProvider


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="REVORA Review Quality Benchmark CLI",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--provider",
        type=str,
        default="mock",
        help="Provider name to evaluate (mock, openai, anthropic, gemini, groq)",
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


async def run_evaluation(
    provider_name: str = "mock",
    mode: str = "ai",
    output_json: str = "",
    output_md: str = "",
) -> QualityBenchmarkReport:
    if provider_name.lower() == "mock":  # noqa: SIM108
        provider = MockAIProvider()
    else:
        provider = get_ai_provider()

    evaluator = ReviewQualityEvaluator(dataset=EVALUATION_DATASET)
    report = await evaluator.run_benchmark(provider=provider, mode=mode)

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
    print(f"Provider: {args.provider} | Mode: {args.mode}")
    print(f"Dataset: {len(EVALUATION_DATASET)} test cases\n")

    try:
        report = await run_evaluation(
            provider_name=args.provider,
            mode=args.mode,
            output_json=args.output_json,
            output_md=args.output_md,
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
