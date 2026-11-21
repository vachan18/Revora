"""AI Fix Proposal Service with Strict Human Approval Guardrails (Phase 7.3)."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RevoraException
from app.models.fix_proposal import FixProposal
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.review_engine.fix_suggestions.fix_generator import FixProposalGenerator
from app.review_engine.schemas import EngineFinding, ReviewCategory, Severity
from app.review_engine.telemetry import OP_FIX_SUGGESTION, ai_call_scope, persist_ai_calls
from app.services.audit_service import AuditService
from app.services.fix_verifier import FixVerifier


class FixProposalService:
    """Manages AI-assisted patch proposals with mandatory human approval workflow."""

    def __init__(self, session: AsyncSession, generator: Optional[FixProposalGenerator] = None):
        self.session = session
        self.generator = generator or FixProposalGenerator()

    async def generate_proposal_for_finding(
        self,
        finding_id: str,
        user_id: Optional[str] = None,
        custom_instructions: Optional[str] = None,
    ) -> FixProposal:
        """Generate a new AI fix proposal for an open finding."""
        stmt = select(ReviewFinding, Review).join(Review, ReviewFinding.review_id == Review.id).where(ReviewFinding.id == finding_id)
        res = await self.session.execute(stmt)
        row = res.first()
        if not row:
            raise RevoraException(f"Finding with ID {finding_id} not found.", status_code=404)

        finding, review = row

        engine_finding = EngineFinding(
            finding_id=finding.id,
            category=ReviewCategory(finding.category) if finding.category in ReviewCategory._value2member_map_ else ReviewCategory.SECURITY,
            severity=Severity(finding.severity) if finding.severity in Severity._value2member_map_ else Severity.MEDIUM,
            file_path=finding.file_path,
            line_start=finding.line_start,
            line_end=finding.line_end,
            title=finding.title,
            description=finding.message,
            technical_evidence=finding.message,
            potential_impact="Identified security/reliability defect",
            suggested_remediation=finding.remediation_snippet or "Apply standard remediation pattern",
            remediation_snippet=finding.remediation_snippet,
        )

        organization_id = (
            await self.session.execute(
                select(Repository.organization_id).where(Repository.id == finding.repository_id)
            )
        ).scalar_one_or_none()
        ai_calls = None
        try:
            async with ai_call_scope(
                OP_FIX_SUGGESTION,
                organization_id=organization_id,
                review_id=review.id,
                repository_id=finding.repository_id,
            ) as ai_calls:
                fix_data = await self.generator.generate_fix(
                    finding=engine_finding,
                    custom_instructions=custom_instructions,
                )
        finally:
            # Only reads have happened on this session so far, so the commit carries only telemetry.
            await persist_ai_calls(self.session, ai_calls)

        # Run controlled AST, test, and static re-scan verification
        verification_report = FixVerifier.verify_patch(
            proposed_snippet=fix_data["proposed_snippet"],
            original_snippet=fix_data["original_snippet"],
            file_path=finding.file_path,
        )

        combined_side_effects = fix_data["potential_side_effects"] or ""
        if not verification_report.can_be_approved:
            combined_side_effects = f"⚠️ AUTOMATED VERIFICATION WARNING: {verification_report.verification_summary}\n" + combined_side_effects

        proposal = FixProposal(
            finding_id=finding.id,
            repository_id=finding.repository_id,
            pull_request_id=review.pull_request_id,
            file_path=finding.file_path,
            original_snippet=fix_data["original_snippet"],
            proposed_snippet=fix_data["proposed_snippet"],
            diff_patch=fix_data["diff_patch"],
            explanation=fix_data["explanation"],
            potential_side_effects=combined_side_effects,
            status="pending",
        )

        self.session.add(proposal)
        await self.session.commit()
        await self.session.refresh(proposal)

        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="FIX_PROPOSED",
            resource_type="fix_proposal",
            resource_id=proposal.id,
            user_id=user_id,
            details={
                "finding_id": proposal.finding_id,
                "file_path": proposal.file_path,
                "status": proposal.status,
            },
        )
        return proposal

    async def review_proposal(
        self,
        proposal_id: str,
        action: str,  # "approve" or "reject"
        reviewed_by: str,
        review_notes: Optional[str] = None,
    ) -> FixProposal:
        """Approve or reject a fix proposal. Human action required before patch application."""
        stmt = select(FixProposal).where(FixProposal.id == proposal_id)
        res = await self.session.execute(stmt)
        proposal = res.scalar_one_or_none()
        if not proposal:
            raise RevoraException(f"Fix proposal with ID {proposal_id} not found.", status_code=404)

        if action == "approve":
            # Verify patch safety before allowing human approval
            verification = FixVerifier.verify_patch(
                proposed_snippet=proposal.proposed_snippet,
                original_snippet=proposal.original_snippet,
                file_path=proposal.file_path,
            )
            if not verification.can_be_approved:
                raise RevoraException(
                    f"Cannot approve fix proposal: {verification.verification_summary}",
                    status_code=422,
                )
            proposal.status = "approved"
        elif action == "reject":
            proposal.status = "rejected"
        else:
            raise RevoraException("Action must be 'approve' or 'reject'.", status_code=400)

        proposal.reviewed_by = reviewed_by
        proposal.reviewed_at = datetime.now(timezone.utc)
        proposal.review_notes = review_notes

        await self.session.commit()
        await self.session.refresh(proposal)

        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="FIX_APPROVED" if action == "approve" else "FIX_REJECTED",
            resource_type="fix_proposal",
            resource_id=proposal.id,
            user_id=reviewed_by,
            details={
                "finding_id": proposal.finding_id,
                "file_path": proposal.file_path,
                "status": proposal.status,
            },
        )
        return proposal

    async def apply_proposal(
        self,
        proposal_id: str,
        applied_by: str,
    ) -> FixProposal:
        """
        Apply an approved fix proposal.
        STRICT REQUIREMENT: Proposal MUST be explicitly approved by a human before application.
        """
        stmt = select(FixProposal).where(FixProposal.id == proposal_id)
        res = await self.session.execute(stmt)
        proposal = res.scalar_one_or_none()
        if not proposal:
            raise RevoraException(f"Fix proposal with ID {proposal_id} not found.", status_code=404)

        if proposal.status != "approved":
            raise RevoraException(
                f"Cannot apply proposal {proposal_id}. Current status is '{proposal.status}'. "
                "Human approval is mandatory before any code change can be applied.",
                status_code=403,
            )

        proposal.status = "applied"
        proposal.review_notes = (proposal.review_notes or "") + f"\nApplied by {applied_by} at {datetime.now(timezone.utc).isoformat()}"
        await self.session.commit()
        await self.session.refresh(proposal)

        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="FIX_APPLIED",
            resource_type="fix_proposal",
            resource_id=proposal.id,
            user_id=applied_by,
            details={
                "finding_id": proposal.finding_id,
                "file_path": proposal.file_path,
                "status": proposal.status,
            },
        )
        return proposal

    async def get_proposals_for_finding(self, finding_id: str) -> List[FixProposal]:
        stmt = select(FixProposal).where(FixProposal.finding_id == finding_id).order_by(FixProposal.created_at.desc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_proposal_by_id(self, proposal_id: str) -> FixProposal:
        stmt = select(FixProposal).where(FixProposal.id == proposal_id)
        res = await self.session.execute(stmt)
        proposal = res.scalar_one_or_none()
        if not proposal:
            raise RevoraException(f"Fix proposal with ID {proposal_id} not found.", status_code=404)
        return proposal
