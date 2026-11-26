"""Review Finding Service."""

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.finding_identity import FindingIdentity
from app.models.review_finding import ReviewFinding
from app.repositories.review_repository import FindingRepository
from app.schemas.finding import FindingCreate, FindingUpdate
from app.services.audit_service import AuditService


class FindingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.finding_repo = FindingRepository(session)

    async def get_by_id(self, finding_id: str) -> ReviewFinding:
        finding = await self.finding_repo.get_by_id(finding_id)
        if not finding:
            raise NotFoundError("Finding", finding_id)
        return finding

    async def _sync_identity(self, finding: ReviewFinding) -> None:
        """Carry a triage decision to the finding's PR-scoped identity so it survives later pushes (#115).

        Dismissing suppresses the identity (no further comments, not blocking); confirming or
        re-opening a dismissed finding makes the identity open again.
        """
        if not finding.identity_id:
            return
        identity = await self.session.get(FindingIdentity, finding.identity_id)
        if identity is None:
            return
        if finding.finding_status == "dismissed_false_positive":
            identity.status = "suppressed"
        elif finding.finding_status in ("open", "confirmed") and identity.status == "suppressed":
            identity.status = "open"

    async def create_finding(self, data: FindingCreate) -> ReviewFinding:
        finding = ReviewFinding(
            review_id=data.review_id,
            repository_id=data.repository_id,
            file_path=data.file_path,
            line_start=data.line_start,
            line_end=data.line_end,
            severity=data.severity,
            category=data.category,
            title=data.title,
            message=data.message,
            remediation_snippet=data.remediation_snippet,
            confidence_score=data.confidence_score,
            source=data.source,
            rule_id=data.rule_id,
            cwe_id=data.cwe_id,
            owasp_category=data.owasp_category,
            finding_status=data.finding_status,
            dismissal_reason=data.dismissal_reason,
            is_resolved=False,
        )
        return await self.finding_repo.create(finding)

    async def update_finding(self, finding_id: str, data: FindingUpdate) -> ReviewFinding:
        finding = await self.get_by_id(finding_id)
        if data.is_resolved is not None:
            finding.is_resolved = data.is_resolved
            finding.resolved_at = datetime.now(timezone.utc) if data.is_resolved else None
        if data.finding_status is not None:
            finding.finding_status = data.finding_status
        if data.dismissal_reason is not None:
            finding.dismissal_reason = data.dismissal_reason
        await self._sync_identity(finding)
        updated = await self.finding_repo.update(finding)
        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="FINDING_STATUS_UPDATED",
            resource_type="review_finding",
            resource_id=updated.id,
            details={
                "severity": updated.severity,
                "category": updated.category,
                "finding_status": updated.finding_status,
                "is_resolved": updated.is_resolved,
            },
        )
        return updated

    async def dismiss_finding(self, finding_id: str, dismissal_reason: str) -> ReviewFinding:
        """Dismiss a finding as a false positive or accepted risk with justification."""
        finding = await self.get_by_id(finding_id)
        finding.finding_status = "dismissed_false_positive"
        finding.dismissal_reason = dismissal_reason
        finding.is_resolved = True
        finding.resolved_at = datetime.now(timezone.utc)
        await self._sync_identity(finding)
        updated = await self.finding_repo.update(finding)
        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="FINDING_STATUS_UPDATED",
            resource_type="review_finding",
            resource_id=updated.id,
            details={
                "severity": updated.severity,
                "category": updated.category,
                "finding_status": updated.finding_status,
                "is_resolved": updated.is_resolved,
            },
        )
        return updated

    async def confirm_finding(self, finding_id: str) -> ReviewFinding:
        """Confirm a finding as an active security flaw requiring developer fix."""
        finding = await self.get_by_id(finding_id)
        finding.finding_status = "confirmed"
        await self._sync_identity(finding)
        updated = await self.finding_repo.update(finding)
        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="FINDING_STATUS_UPDATED",
            resource_type="review_finding",
            resource_id=updated.id,
            details={
                "severity": updated.severity,
                "category": updated.category,
                "finding_status": updated.finding_status,
                "is_resolved": updated.is_resolved,
            },
        )
        return updated

    async def get_security_telemetry(
        self, repository_id: Optional[str] = None, organization_id: Optional[str] = None
    ) -> dict:
        """Retrieve aggregated security telemetry across scanners and categories."""
        from sqlalchemy import select

        from app.models.repository import Repository

        query = select(ReviewFinding)
        if repository_id:
            query = query.where(ReviewFinding.repository_id == repository_id)
        elif organization_id:
            query = query.join(Repository, ReviewFinding.repository_id == Repository.id).where(
                Repository.organization_id == organization_id
            )

        all_findings = list((await self.session.execute(query)).scalars().all())

        by_severity = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        by_category = {}
        by_source = {}
        by_status = {}
        by_cwe = {}

        for f in all_findings:
            sev = f.severity.lower() if f.severity else "medium"
            by_severity[sev] = by_severity.get(sev, 0) + 1

            cat = f.category or "general"
            by_category[cat] = by_category.get(cat, 0) + 1

            src = f.source or "unknown"
            by_source[src] = by_source.get(src, 0) + 1

            status = f.finding_status or "open"
            by_status[status] = by_status.get(status, 0) + 1

            if f.cwe_id:
                by_cwe[f.cwe_id] = by_cwe.get(f.cwe_id, 0) + 1

        return {
            "total_findings": len(all_findings),
            "findings_by_severity": by_severity,
            "findings_by_category": by_category,
            "findings_by_source": by_source,
            "findings_by_status": by_status,
            "findings_by_cwe": by_cwe,
        }

    async def list_findings(
        self,
        repository_id: Optional[str] = None,
        organization_id: Optional[str] = None,
        review_id: Optional[str] = None,
        severity: Optional[str] = None,
        category: Optional[str] = None,
        is_resolved: Optional[bool] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[ReviewFinding], int]:
        return await self.finding_repo.list_findings(
            repository_id=repository_id,
            organization_id=organization_id,
            review_id=review_id,
            severity=severity,
            category=category,
            is_resolved=is_resolved,
            skip=skip,
            limit=limit,
        )

