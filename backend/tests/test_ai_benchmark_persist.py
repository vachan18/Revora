"""Benchmark runner: provider selection and persisted benchmark runs (Issue #117)."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import RevoraException
from app.models.ai_benchmark_run import AIBenchmarkRun
from app.models.ai_call_event import AICallEvent
from app.review_engine.evaluation.dataset import DATASET_VERSION, EVALUATION_DATASET
from app.review_engine.telemetry import OP_BENCHMARK


@pytest.mark.asyncio
async def test_runner_honours_requested_provider_and_model():
    from app.review_engine.evaluation.runner import run_evaluation

    report = await run_evaluation(provider_name="mock", model_name="mock-bench-2")

    assert report.provider_name == "mock"
    assert report.model_name == "mock-bench-2"


@pytest.mark.asyncio
async def test_runner_rejects_unknown_provider_instead_of_falling_back():
    from app.review_engine.evaluation.runner import run_evaluation

    with pytest.raises(RevoraException):
        await run_evaluation(provider_name="not-a-provider")


@pytest.mark.asyncio
async def test_runner_does_not_touch_the_database_without_persist(monkeypatch, db_session):
    import app.core.database as database
    from app.review_engine.evaluation.runner import run_evaluation

    def _fail():  # pragma: no cover - only runs on regression
        raise AssertionError("database used without --persist")

    monkeypatch.setattr(database, "AsyncSessionLocal", _fail)
    await run_evaluation(provider_name="mock")

    assert (await db_session.execute(select(AIBenchmarkRun))).scalars().all() == []


@pytest.mark.asyncio
async def test_persisted_run_stores_quality_usage_and_linked_call_events(monkeypatch, db_session):
    import app.core.database as database
    from app.review_engine.evaluation.runner import run_evaluation

    # Bind to the fixture's engine: the in-memory test DB only exists there.
    factory = async_sessionmaker(bind=db_session.bind, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(database, "AsyncSessionLocal", factory)
    monkeypatch.setenv("GIT_SHA", "abc123")

    report = await run_evaluation(provider_name="mock", mode="ai", persist=True)

    runs = (await db_session.execute(select(AIBenchmarkRun))).scalars().all()
    assert len(runs) == 1
    run = runs[0]
    assert (run.provider, run.model, run.mode) == ("mock", "mock-v1", "ai")
    assert run.dataset_version == DATASET_VERSION
    assert run.case_count == len(EVALUATION_DATASET)
    assert run.precision == report.precision
    assert run.recall == report.recall
    assert run.f1_score == report.f1_score
    assert run.passed_gates is report.all_gates_passed()
    assert run.git_sha == "abc123"
    # The mock provider reports token usage but is free to run.
    assert run.total_input_tokens and run.total_input_tokens > 0
    assert run.total_cost_usd is None or run.total_cost_usd == 0

    events = (
        (await db_session.execute(select(AICallEvent).where(AICallEvent.benchmark_run_id == run.id))).scalars().all()
    )
    assert events, "benchmark AI calls must be persisted and linked to the run"
    assert all(e.operation == OP_BENCHMARK for e in events)
    assert all(e.organization_id is None for e in events)
