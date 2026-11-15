"""API Endpoints for AI Fix Suggestions and Approval Workflow (Phase 7.3)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, verify_repository_access
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import UserSession
from app.schemas.fix_proposal import (
    ApplyFixResult,
    FixProposalCreate,
    FixProposalRead,
    FixProposalReviewRequest,
)
from app.services.fix_proposal_service import FixProposalService

router = APIRouter(tags=["AI Fix Proposals"])


@router.post("/findings/{finding_id}/fix-proposal", response_model=FixProposalRead, status_code=status.HTTP_201_CREATED)
async def generate_fix_proposal(
    finding_id: str,
    body: Optional[FixProposalCreate] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate an AI remediation proposal with before/after snippets and side-effects analysis."""
    from app.services.finding_service import FindingService
    finding = await FindingService(db).get_by_id(finding_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(finding.repository_id, session, db)

    service = FixProposalService(db)
    custom_inst = body.custom_instructions if body else None
    return await service.generate_proposal_for_finding(
        finding_id=finding_id,
        user_id=current_user.id,
        custom_instructions=custom_inst,
    )


@router.get("/findings/{finding_id}/fix-proposals", response_model=List[FixProposalRead])
async def list_proposals_for_finding(
    finding_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all generated fix proposals for a finding."""
    from app.services.finding_service import FindingService
    finding = await FindingService(db).get_by_id(finding_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(finding.repository_id, session, db)

    service = FixProposalService(db)
    return await service.get_proposals_for_finding(finding_id)


@router.get("/fix-proposals/{proposal_id}", response_model=FixProposalRead)
async def get_fix_proposal(
    proposal_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve details and diff patch for a fix proposal."""
    service = FixProposalService(db)
    proposal = await service.get_proposal_by_id(proposal_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(proposal.repository_id, session, db)
    return proposal


@router.post("/fix-proposals/{proposal_id}/review", response_model=FixProposalRead)
async def review_fix_proposal(
    proposal_id: str,
    body: FixProposalReviewRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Approve or reject a fix proposal. Human approval is mandatory before application."""
    service = FixProposalService(db)
    proposal = await service.get_proposal_by_id(proposal_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(proposal.repository_id, session, db)
    return await service.review_proposal(
        proposal_id=proposal_id,
        action=body.action,
        reviewed_by=current_user.email,
        review_notes=body.review_notes,
    )


@router.post("/fix-proposals/{proposal_id}/apply", response_model=ApplyFixResult)
async def apply_fix_proposal(
    proposal_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Apply an approved code change. Strictly enforces approved status."""
    service = FixProposalService(db)
    proposal = await service.get_proposal_by_id(proposal_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(proposal.repository_id, session, db)
    updated = await service.apply_proposal(proposal_id=proposal_id, applied_by=current_user.email)
    return ApplyFixResult(
        proposal_id=updated.id,
        status=updated.status,
        message="Code patch successfully marked as applied following human approval.",
        applied_at=updated.reviewed_at or updated.updated_at,
    )
