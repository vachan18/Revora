"""Review Finding Service."""

from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import NotFoundError
from app.models.review_finding import ReviewFinding
from app.repositories.review_repository import FindingRepository
from app.schemas.finding import FindingCreate, FindingUpdate


class FindingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.finding_repo = FindingRepository(session)

    async def get_by_id(self, finding_id: str) -> ReviewFinding:
        finding = await self.finding_repo.get_by_id(finding_id)
        if not finding:
            raise NotFoundError("Finding", finding_id)
        return finding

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
            is_resolved=False,
        )
        return await self.finding_repo.create(finding)

    async def update_finding(self, finding_id: str, data: FindingUpdate) -> ReviewFinding:
        finding = await self.get_by_id(finding_id)
        if data.is_resolved is not None:
            finding.is_resolved = data.is_resolved
            finding.resolved_at = datetime.now(timezone.utc) if data.is_resolved else None
        return await self.finding_repo.update(finding)

    async def list_findings(
        self,
        repository_id: Optional[str] = None,
        review_id: Optional[str] = None,
        severity: Optional[str] = None,
        category: Optional[str] = None,
        is_resolved: Optional[bool] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[ReviewFinding], int]:
        return await self.finding_repo.list_findings(
            repository_id=repository_id,
            review_id=review_id,
            severity=severity,
            category=category,
            is_resolved=is_resolved,
            skip=skip,
            limit=limit,
        )

