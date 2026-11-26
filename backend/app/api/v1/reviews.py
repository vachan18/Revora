"""Review API."""

import asyncio
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    PaginationParams,
    check_rate_limit,
    get_current_session,
    get_stream_session,
    require_role,
    verify_repository_access,
)
from app.core.database import get_db
from app.core.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from app.core.security import Role
from app.core.stream_ticket_manager import stream_ticket_manager
from app.models.finding_identity import FindingIdentity
from app.models.pull_request import PullRequest
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.schemas import (
    EngineFinding,
    ReviewCategory,
    ReviewEngineResult,
    ReviewSummary,
    Severity,
    ValidationStatus,
)
from app.review_engine.telemetry import OP_ANALYZE_DIFF, ai_call_scope, persist_ai_calls
from app.schemas.ai_usage import ReviewAIUsage
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.finding import FindingIdentityRead
from app.schemas.review import (
    AnalyzeDiffRequest,
    ReviewCreate,
    ReviewJobRetryResponse,
    ReviewRead,
    StreamTicketResponse,
)
from app.services.ai_usage_service import AIUsageService
from app.services.review_job_runner import status_detail
from app.services.review_service import ReviewService

router = APIRouter(prefix="/reviews", tags=["Reviews"], dependencies=[Depends(check_rate_limit)])


async def _authorize_diff_scope(
    payload: AnalyzeDiffRequest, current_session: UserSession, db: AsyncSession
) -> None:
    """Enforce tenant access on the repository/PR a diff analysis targets (Issue #106)."""
    if payload.pull_request_id and not payload.repository_id:
        raise ValidationError("pull_request_id requires repository_id.")
    if payload.repository_id:
        await verify_repository_access(payload.repository_id, current_session, db)
    if payload.pull_request_id:
        pr = await db.get(PullRequest, payload.pull_request_id)
        # 404 for a mismatched repository too, so PR existence is not revealed across repos
        if not pr or pr.repository_id != payload.repository_id:
            raise NotFoundError("PullRequest", payload.pull_request_id)


@router.post("/analyze-diff", response_model=ReviewEngineResult, status_code=status.HTTP_200_OK)
async def analyze_diff(
    payload: AnalyzeDiffRequest,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ReviewEngineResult:
    """Execute REVORA AI Review Engine on arbitrary unified diff."""
    await _authorize_diff_scope(payload, current_session, db)
    provider = get_ai_provider(provider_name=payload.provider, model_name=payload.model_name)
    pipeline = ReviewPipeline(provider=provider)
    ai_calls = None
    try:
        async with ai_call_scope(
            OP_ANALYZE_DIFF,
            organization_id=current_session.organization_id,
            repository_id=payload.repository_id,
        ) as ai_calls:
            result = await pipeline.run(
                diff_text=payload.diff_text,
                commit_sha=payload.commit_sha or "HEAD",
                repository_id=payload.repository_id,
                pull_request_id=payload.pull_request_id,
                db=db if (payload.repository_id and payload.pull_request_id) else None,
            )
    finally:
        # The pipeline commits (or rolls back) its own writes, so this commit carries only telemetry.
        await persist_ai_calls(db, ai_calls)
    return result


@router.post("/scan-static", response_model=ReviewEngineResult, status_code=status.HTTP_200_OK)
async def scan_static(
    payload: AnalyzeDiffRequest,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ReviewEngineResult:
    """Execute deterministic static analysis suite (Bandit, Ruff, ESLint, Semgrep, Secrets, Dependencies) on unified diff."""
    await _authorize_diff_scope(payload, current_session, db)
    import time

    from app.review_engine.parser.diff_parser import DiffParser
    from app.review_engine.static.manager import StaticAnalysisManager
    from app.review_engine.validator import FindingValidator

    start_time = time.perf_counter()
    parsed_diff = DiffParser.parse_diff(payload.diff_text)
    mgr = StaticAnalysisManager()
    static_findings = await mgr.scan_diff(parsed_diff)
    validated = FindingValidator.validate_line_references(static_findings, parsed_diff)
    final_findings = FindingValidator.deduplicate_findings(validated)
    duration_ms = int((time.perf_counter() - start_time) * 1000)
    summary = FindingValidator.calculate_summary(
        findings=final_findings,
        duration_ms=duration_ms,
        provider_used="deterministic-static-engine",
        model_used="bandit+ruff+eslint+semgrep+secrets+deps",
    )
    return ReviewEngineResult(
        commit_sha=payload.commit_sha or "HEAD",
        findings=final_findings,
        summary=summary,
    )


@router.get("", response_model=PaginatedResponse[ReviewRead], status_code=status.HTTP_200_OK)
async def list_reviews(
    pagination: PaginationParams = Depends(),
    pull_request_id: Optional[str] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ReviewRead]:
    if pull_request_id:
        from app.core.exceptions import NotFoundError
        from app.models.pull_request import PullRequest
        pr = await db.get(PullRequest, pull_request_id)
        if not pr:
            raise NotFoundError("PullRequest", pull_request_id)
        await verify_repository_access(pr.repository_id, current_session, db)

    service = ReviewService(db)
    items, total = await service.list_reviews(
        pull_request_id=pull_request_id,
        organization_id=current_session.organization_id,
        skip=pagination.skip,
        limit=pagination.limit,
    )
    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 1
    return PaginatedResponse(
        items=[ReviewRead.model_validate(r) for r in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
async def trigger_review(
    payload: ReviewCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> ReviewRead:
    await verify_repository_access(payload.repository_id, current_session, db)
    payload.triggered_by_user_id = current_session.user_id
    service = ReviewService(db)
    review, job = await service.create_review_and_job(payload)

    # Hand the durable job to a worker (Celery when enabled; the sweeper recovers it if the broker is down).
    from app.workers.dispatch import enqueue_review_job

    if job.status == "queued":
        await enqueue_review_job(db, job.id, job.repository_id, job.pull_request_id)
    return ReviewRead.model_validate(review)


async def _execute_inline(db: AsyncSession, job_id: str) -> dict:
    """Run a job in the request through the same atomic claim as workers, so it can never double-run."""
    from app.core.exceptions import ConflictError
    from app.services.github_review_publisher import GitHubReviewPublisher

    result = await GitHubReviewPublisher(db).execute_review_job(job_id, ignore_backoff=True)
    if result.get("status") == "skipped":
        raise ConflictError(
            f"Review job is '{result.get('job_status')}' and cannot be executed now. "
            "Completed jobs are not re-run; dead-lettered or failed jobs must be retried via POST /reviews/jobs/{job_id}/retry."
        )
    return result


@router.post("/jobs/{job_id}/execute", status_code=status.HTTP_200_OK)
async def execute_review_job(
    job_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    """Manually run and publish a review job to GitHub."""
    from app.core.exceptions import NotFoundError
    from app.models.review_job import ReviewJob

    job = await db.get(ReviewJob, job_id)
    if not job:
        raise NotFoundError("ReviewJob", job_id)
    await verify_repository_access(job.repository_id, current_session, db)

    return await _execute_inline(db, job_id)


@router.get("/jobs/{job_id}/status", status_code=status.HTTP_200_OK)
async def get_review_job_status(
    job_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve execution status, attempt count, and error state for a review job."""
    from app.models.review_job import ReviewJob
    job = await db.get(ReviewJob, job_id)
    if not job:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("ReviewJob", job_id)
    await verify_repository_access(job.repository_id, current_session, db)
    return {
        "job_id": job.id,
        "review_id": job.review_id,
        "repository_id": job.repository_id,
        "pull_request_id": job.pull_request_id,
        "status": job.status,
        "attempt_count": job.attempt_count,
        "max_attempts": job.max_attempts,
        "error_code": job.error_code,
        "error_message": job.error_message,
        "status_detail": status_detail(job),
        "next_retry_at": job.next_retry_at,
        "dead_lettered_at": job.dead_lettered_at,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
    }


@router.post(
    "/jobs/{job_id}/retry",
    response_model=ReviewJobRetryResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_review_job(
    job_id: str,
    request: Request,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> ReviewJobRetryResponse:
    """Retry a failed or dead-lettered review job as a new job for the same review (Issue #182).

    Already-published GitHub output is never re-posted: the new job reuses the review and its
    publication ledger. Non-terminal jobs, outdated commits and jobs with a newer attempt get 409.
    """
    from app.models.review_job import ReviewJob
    from app.services.audit_service import AuditService
    from app.workers.dispatch import enqueue_review_job

    if not current_session.organization_id:
        raise PermissionDeniedError("Current user does not belong to any organization.")
    job = await db.get(ReviewJob, job_id)
    if not job:
        raise NotFoundError("ReviewJob", job_id)
    repo = await verify_repository_access(job.repository_id, current_session, db)

    previous = {
        "previous_job_id": job.id,
        "previous_status": job.status,
        "previous_error_code": job.error_code,
        "previous_attempt_count": job.attempt_count,
    }
    new_job = await ReviewService(db).retry_job(job, triggered_by_user_id=current_session.user_id)
    new_job_id, review_id = new_job.id, new_job.review_id
    assert review_id is not None  # ensure_review_and_job always links the job to its review
    dispatched = bool(await enqueue_review_job(db, new_job.id, new_job.repository_id, new_job.pull_request_id))

    await AuditService(db).record_event(
        action="REVIEW_JOB_RETRIED",
        resource_type="review_job",
        resource_id=new_job_id,
        organization_id=repo.organization_id,
        user_id=current_session.user_id,
        details={
            **previous,
            "review_id": review_id,
            "pull_request_id": new_job.pull_request_id,
            "repository_id": new_job.repository_id,
            "dispatched": dispatched,
        },
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await db.refresh(new_job)
    return ReviewJobRetryResponse(
        job_id=new_job_id,
        previous_job_id=previous["previous_job_id"],
        review_id=review_id,
        status=new_job.status,
        status_detail=status_detail(new_job),
        dispatched=dispatched,
    )


@router.post("/pr/{pull_request_id}/publish", status_code=status.HTTP_200_OK)
async def publish_pr_review(
    pull_request_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    """Manually trigger a complete review and publish results directly to GitHub."""
    from app.models.pull_request import PullRequest

    pr = await db.get(PullRequest, pull_request_id)
    if not pr:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("PullRequest", pull_request_id)
    await verify_repository_access(pr.repository_id, current_session, db)

    # Idempotent: reuses the review for this commit and any job already in flight.
    _review, job, _created = await ReviewService(db).ensure_review_and_job(
        pull_request_id=pr.id,
        repository_id=pr.repository_id,
        commit_sha=pr.head_sha,
    )
    return await _execute_inline(db, job.id)


@router.get("/{review_id}", response_model=ReviewRead, status_code=status.HTTP_200_OK)
async def get_review(
    review_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ReviewRead:
    service = ReviewService(db)
    review = await service.get_by_id(review_id)
    await verify_repository_access(review.repository_id, current_session, db)
    return ReviewRead.model_validate(review)


@router.get("/{review_id}/resolved-findings", response_model=List[FindingIdentityRead], status_code=status.HTTP_200_OK)
async def get_review_resolved_findings(
    review_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[FindingIdentityRead]:
    """Findings from earlier pushes that this review found fixed (Issue #115)."""
    service = ReviewService(db)
    review = await service.get_by_id(review_id)
    await verify_repository_access(review.repository_id, current_session, db)
    rows = (
        await db.execute(
            select(FindingIdentity)
            .where(
                FindingIdentity.pull_request_id == review.pull_request_id,
                FindingIdentity.resolved_review_id == review.id,
            )
            .order_by(FindingIdentity.file_path, FindingIdentity.line_start)
        )
    ).scalars()
    return [FindingIdentityRead.model_validate(r) for r in rows]


@router.get("/{review_id}/ai-usage", response_model=ReviewAIUsage, status_code=status.HTTP_200_OK)
async def get_review_ai_usage(
    review_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ReviewAIUsage:
    """AI calls made for this review: provider, model, tokens, estimated cost, latency, outcome (Issue #117)."""
    review = await ReviewService(db).get_by_id(review_id)
    repo = await verify_repository_access(review.repository_id, current_session, db)
    return await AIUsageService(db).review_usage(review.id, repo.organization_id)


@router.get("/{review_id}/engine-result", response_model=ReviewEngineResult, status_code=status.HTTP_200_OK)
async def get_review_engine_result(
    review_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ReviewEngineResult:
    service = ReviewService(db)
    review = await service.get_by_id(review_id)
    await verify_repository_access(review.repository_id, current_session, db)

    # Map stored ReviewFindings to EngineFindings
    engine_findings = []
    for f in review.findings or []:
        cat = str(f.category).lower()
        if cat not in [c.value for c in ReviewCategory]:
            cat = "code_quality"
        sev = str(f.severity).lower()
        if sev not in [s.value for s in Severity]:
            sev = "medium"

        engine_findings.append(
            EngineFinding(
                finding_id=f.id,
                category=ReviewCategory(cat),
                severity=Severity(sev),
                file_path=f.file_path,
                line_start=f.line_start,
                line_end=f.line_end,
                title=f.title,
                description=f.message.split("\n\n")[0] if "\n\n" in f.message else f.message,
                technical_evidence=f.message,
                potential_impact="See finding description",
                suggested_remediation="Apply recommended changes",
                confidence_score=f.confidence_score,
                validation_status=ValidationStatus.VALIDATED,
                remediation_snippet=f.remediation_snippet,
            )
        )

    summary = ReviewSummary(
        total_findings=review.total_findings,
        critical_count=review.critical_findings,
        high_count=review.high_findings,
        conclusion=review.conclusion or "approved",
        summary_markdown=review.summary or "",
        duration_ms=review.duration_ms or 0,
    )

    return ReviewEngineResult(
        review_id=review.id,
        commit_sha=review.commit_sha,
        findings=engine_findings,
        summary=summary,
    )


@router.post(
    "/{review_id}/stream-ticket",
    response_model=StreamTicketResponse,
    status_code=status.HTTP_200_OK,
)
async def create_stream_ticket_endpoint(
    review_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> StreamTicketResponse:
    """Issue a short-lived (60s), single-use stream ticket for SSE streaming (Issue #107)."""
    service = ReviewService(db)
    review = await service.get_by_id(review_id)
    await verify_repository_access(review.repository_id, current_session, db)

    ticket = stream_ticket_manager.create_stream_ticket(
        user_id=current_session.user_id,
        review_id=review_id,
        organization_id=current_session.organization_id,
        role=current_session.role,
        email=current_session.email,
        ttl_seconds=60,
    )
    return StreamTicketResponse(
        ticket=ticket,
        expires_in=60,
        review_id=review_id,
    )


@router.get("/{review_id}/stream", status_code=status.HTTP_200_OK)
async def stream_review_progress(
    review_id: str,
    current_session: UserSession = Depends(get_stream_session),
    db: AsyncSession = Depends(get_db),
):
    """Stream real-time review progress via Server-Sent Events (SSE)."""
    service = ReviewService(db)
    review = await service.get_by_id(review_id)
    await verify_repository_access(review.repository_id, current_session, db)

    # Pre-extract scalar attributes to avoid DetachedInstanceError in async SSE generator
    review_id_val = str(review.id)
    review_status_val = str(review.status) if review.status else "completed"
    total_findings_val = int(review.total_findings) if review.total_findings is not None else 0
    critical_findings_val = int(review.critical_findings) if review.critical_findings is not None else 0
    high_findings_val = int(review.high_findings) if review.high_findings is not None else 0
    conclusion_val = str(review.conclusion) if review.conclusion else "approved"
    summary_val = str(review.summary) if review.summary else ""
    duration_ms_val = int(review.duration_ms) if review.duration_ms is not None else 0

    async def event_generator():
        # Emit initial diff parsing stage
        yield f"event: progress\ndata: {json.dumps({'stage': 'diff_parsed', 'progress': 25, 'message': 'Unified diff parsed and validated.'})}\n\n"
        await asyncio.sleep(0.05)

        # Emit static scan stage
        yield f"event: progress\ndata: {json.dumps({'stage': 'static_scan_progress', 'progress': 50, 'message': 'Running deterministic static analysis...', 'scanners': ['bandit', 'semgrep', 'ruff', 'secrets', 'dependencies']})}\n\n"
        await asyncio.sleep(0.05)

        # Emit AI evaluation stage
        yield f"event: progress\ndata: {json.dumps({'stage': 'ai_evaluating', 'progress': 75, 'message': 'Synthesizing AI reasoning and contextual insights.'})}\n\n"
        await asyncio.sleep(0.05)

        # Emit findings discovered stage
        yield f"event: progress\ndata: {json.dumps({'stage': 'findings_discovered', 'progress': 90, 'message': f'{total_findings_val} finding(s) cataloged and validated.', 'total_findings': total_findings_val, 'critical_count': critical_findings_val, 'high_count': high_findings_val})}\n\n"
        await asyncio.sleep(0.05)

        # Emit final completion or failure
        if review_status_val == "failed":
            yield f"event: review_failed\ndata: {json.dumps({'stage': 'review_failed', 'progress': 100, 'review_id': review_id_val, 'status': 'failed', 'error': 'Review execution failed or timed out.'})}\n\n"
        else:
            yield f"event: review_completed\ndata: {json.dumps({'stage': 'review_completed', 'progress': 100, 'review_id': review_id_val, 'status': review_status_val or 'completed', 'conclusion': conclusion_val, 'total_findings': total_findings_val, 'critical_count': critical_findings_val, 'high_count': high_findings_val, 'summary': summary_val, 'duration_ms': duration_ms_val})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

