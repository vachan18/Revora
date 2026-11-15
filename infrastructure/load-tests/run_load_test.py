"""Automated Load Benchmark & Stress Test Runner (Cycle 5, Issue #65).

Executes burst stress test (50 concurrent webhooks + 200 concurrent API requests)
and computes response time percentiles, throughput (RPS), and connection stability.
Supports both live HTTP execution and direct ASGI in-process benchmarking.
"""

import asyncio
import hashlib
import hmac
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import httpx

# Ensure backend modules can be imported for ASGI fallback
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from app.main import app as fastapi_app
    from app.core.config import settings
    if not settings.GITHUB_WEBHOOK_SECRET:
        settings.GITHUB_WEBHOOK_SECRET = "uat-secure-webhook-secret-32bytes-minimum"
except ImportError:
    fastapi_app = None

BASE_URL = os.getenv("TARGET_URL", "")
WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "uat-secure-webhook-secret-32bytes-minimum")


@dataclass
class BenchmarkResult:
    scenario: str
    total_requests: int
    successful_requests: int
    rate_limited_429: int
    failed_5xx: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
    avg_ms: float
    throughput_rps: float


def compute_signature(payload_bytes: bytes) -> str:
    return "sha256=" + hmac.new(
        WEBHOOK_SECRET.encode("utf-8"),
        payload_bytes,
        hashlib.sha256,
    ).hexdigest()


async def get_benchmark_client() -> httpx.AsyncClient:
    """Return live HTTP client if TARGET_URL provided, else in-process ASGI client."""
    if BASE_URL:
        return httpx.AsyncClient(base_url=BASE_URL, timeout=30.0)
    elif fastapi_app is not None:
        transport = httpx.ASGITransport(app=fastapi_app)
        return httpx.AsyncClient(transport=transport, base_url="http://benchmark.local", timeout=30.0)
    else:
        return httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=30.0)


async def simulate_webhook_request(client: httpx.AsyncClient, i: int) -> Tuple[int, float]:
    payload = {
        "action": "synchronize",
        "number": i + 100,
        "pull_request": {
            "id": 9000 + i,
            "number": i + 100,
            "title": f"Load Benchmark PR #{i}",
            "state": "open",
            "user": {"login": "benchmark-bot"},
            "head": {"sha": f"c5a1{i:04d}0000000000000000000000000000", "ref": f"feature/bench-{i}"},
            "base": {"ref": "main", "sha": "b456000000000000000000000000000000000000"},
        },
        "repository": {
            "id": 1001,
            "name": "revora-core",
            "full_name": "revora-org/revora-core",
            "owner": {"login": "revora-org"},
            "private": True,
        },
        "installation": {"id": 12345},
    }
    body = json.dumps(payload).encode("utf-8")
    sig = compute_signature(body)
    headers = {
        "X-GitHub-Event": "pull_request",
        "X-GitHub-Delivery": f"benchmark-delivery-{i}-{time.time()}",
        "X-Hub-Signature-256": sig,
        "Content-Type": "application/json",
    }

    t0 = time.perf_counter()
    try:
        resp = await client.post("/api/v1/webhooks/github", content=body, headers=headers)
        dur = (time.perf_counter() - t0) * 1000
        return resp.status_code, dur
    except Exception:
        dur = (time.perf_counter() - t0) * 1000
        return 500, dur


async def simulate_api_request(client: httpx.AsyncClient, i: int) -> Tuple[int, float]:
    t0 = time.perf_counter()
    try:
        resp = await client.get("/api/v1/health")
        dur = (time.perf_counter() - t0) * 1000
        return resp.status_code, dur
    except Exception:
        dur = (time.perf_counter() - t0) * 1000
        return 500, dur


async def run_webhook_burst_benchmark(burst_count: int = 50) -> BenchmarkResult:
    print(f"\n[1/2] Initiating Webhook Burst Benchmark ({burst_count} concurrent requests)...")
    async with await get_benchmark_client() as client:
        t_start = time.perf_counter()
        tasks = [simulate_webhook_request(client, i) for i in range(burst_count)]
        results = await asyncio.gather(*tasks)
        total_time = time.perf_counter() - t_start

    status_codes = [r[0] for r in results]
    latencies = sorted([r[1] for r in results])

    success = sum(1 for s in status_codes if s in (200, 202))
    rate_limited = sum(1 for s in status_codes if s == 429)
    errors = sum(1 for s in status_codes if s >= 500)

    p50 = latencies[int(len(latencies) * 0.50)]
    p95 = latencies[int(len(latencies) * 0.95)]
    p99 = latencies[int(len(latencies) * 0.99)]
    avg = sum(latencies) / len(latencies)

    return BenchmarkResult(
        scenario="Webhook Burst (50 Concurrent)",
        total_requests=burst_count,
        successful_requests=success,
        rate_limited_429=rate_limited,
        failed_5xx=errors,
        p50_ms=p50,
        p95_ms=p95,
        p99_ms=p99,
        avg_ms=avg,
        throughput_rps=burst_count / total_time if total_time > 0 else 0,
    )


async def run_api_stress_benchmark(req_count: int = 200) -> BenchmarkResult:
    print(f"\n[2/2] Initiating Concurrent API Stress Benchmark ({req_count} concurrent requests)...")
    async with await get_benchmark_client() as client:
        t_start = time.perf_counter()
        tasks = [simulate_api_request(client, i) for i in range(req_count)]
        results = await asyncio.gather(*tasks)
        total_time = time.perf_counter() - t_start

    status_codes = [r[0] for r in results]
    latencies = sorted([r[1] for r in results])

    success = sum(1 for s in status_codes if s == 200)
    rate_limited = sum(1 for s in status_codes if s == 429)
    errors = sum(1 for s in status_codes if s >= 500)

    p50 = latencies[int(len(latencies) * 0.50)]
    p95 = latencies[int(len(latencies) * 0.95)]
    p99 = latencies[int(len(latencies) * 0.99)]
    avg = sum(latencies) / len(latencies)

    return BenchmarkResult(
        scenario="Concurrent API Stress (200 Concurrent)",
        total_requests=req_count,
        successful_requests=success,
        rate_limited_429=rate_limited,
        failed_5xx=errors,
        p50_ms=p50,
        p95_ms=p95,
        p99_ms=p99,
        avg_ms=avg,
        throughput_rps=req_count / total_time if total_time > 0 else 0,
    )


def print_result(res: BenchmarkResult):
    print("=" * 65)
    print(f"Scenario: {res.scenario}")
    print(f"Requests: {res.total_requests} | Success (2xx): {res.successful_requests} | Rate-limited (429): {res.rate_limited_429} | Failed (5xx): {res.failed_5xx}")
    print(f"Throughput: {res.throughput_rps:.1f} req/s")
    print(f"Latency: p50={res.p50_ms:.1f}ms | p95={res.p95_ms:.1f}ms | p99={res.p99_ms:.1f}ms | avg={res.avg_ms:.1f}ms")
    print("=" * 65)


async def init_benchmark_db():
    """Ensure database tables exist and baseline repo is seeded when benchmarking in-process."""
    if not BASE_URL and fastapi_app is not None:
        from app.models.base import Base
        from app.models.organization import Organization
        from app.models.repository import Repository
        from app.core.database import engine, AsyncSessionLocal
        # Import models so metadata is populated
        import app.models  # noqa
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with AsyncSessionLocal() as session:
            from sqlalchemy import select
            res = await session.execute(select(Organization).where(Organization.slug == "revora-org"))
            org = res.scalar_one_or_none()
            if not org:
                org = Organization(name="revora-org", slug="revora-org", billing_plan="enterprise", is_active=True)
                session.add(org)
                await session.flush()

            r_res = await session.execute(select(Repository).where(Repository.github_repo_id == 1001))
            repo = r_res.scalar_one_or_none()
            if not repo:
                repo = Repository(
                    github_repo_id=1001,
                    organization_id=org.id,
                    name="revora-core",
                    full_name="revora-org/revora-core",
                    owner_login="revora-org",
                    is_private=True,
                    default_branch="main",
                    is_active=True,
                )
                session.add(repo)
            await session.commit()


async def main():
    await init_benchmark_db()
    r1 = await run_webhook_burst_benchmark(50)
    print_result(r1)

    r2 = await run_api_stress_benchmark(200)
    print_result(r2)


if __name__ == "__main__":
    asyncio.run(main())
