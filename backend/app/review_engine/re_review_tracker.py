"""Re-Review Tracking and Comment Deduplication Engine.

Prevents duplicate inline comments when new commits are pushed and tracks
findings that were resolved between commit iterations.
"""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Set, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.review_engine.github_formatter import GitHubReviewFormatter
from app.review_engine.schemas import EngineFinding


class ReReviewTracker:
    """Manages comment deduplication and finding resolution across PR commit revisions."""

    FINGERPRINT_REGEX = re.compile(r"<!--\s*revora-fingerprint:\s*([^\s>]+)\s*-->")

    @classmethod
    def extract_existing_fingerprints(cls, existing_comments: List[Dict[str, Any]]) -> Set[str]:
        """Extract all REVORA fingerprints from existing GitHub review comments."""
        fingerprints: Set[str] = set()
        for c in existing_comments:
            body = c.get("body", "")
            match = cls.FINGERPRINT_REGEX.search(body)
            if match:
                fingerprints.add(match.group(1).strip())
        return fingerprints

    @classmethod
    def filter_duplicate_inline_comments(
        cls,
        candidate_comments: List[Tuple[EngineFinding, int]],
        existing_fingerprints: Set[str],
    ) -> Tuple[List[Tuple[EngineFinding, int]], int]:
        """Filter out candidate findings whose fingerprints already exist on the pull request.
        
        Returns:
            (new_candidates, duplicates_suppressed_count)
        """
        new_candidates: List[Tuple[EngineFinding, int]] = []
        suppressed_count = 0

        for finding, line in candidate_comments:
            fp = GitHubReviewFormatter.generate_fingerprint(finding)
            if fp in existing_fingerprints:
                logger.info(f"Suppressed duplicate comment on re-review: {fp}")
                suppressed_count += 1
            else:
                new_candidates.append((finding, line))

        return new_candidates, suppressed_count

    @classmethod
    async def track_resolved_findings(
        cls,
        session: AsyncSession,
        pull_request_id: str,
        current_findings: List[EngineFinding],
    ) -> List[Dict[str, Any]]:
        """Identify previously open findings on this PR that are now resolved.
        
        Marks resolved findings in the database and returns details for the re-review summary.
        """
        # Fetch previous reviews for this PR
        stmt = (
            select(ReviewFinding)
            .join(Review, ReviewFinding.review_id == Review.id)
            .where(
                Review.pull_request_id == pull_request_id,
                ReviewFinding.is_resolved.is_(False),
                ReviewFinding.finding_status != "dismissed_false_positive",
            )
        )
        res = await session.execute(stmt)
        previous_findings = res.scalars().all()

        if not previous_findings:
            return []

        # Build current finding signatures: (file_path, rule_id or title_hash)
        current_signatures: Set[Tuple[str, str]] = set()
        for f in current_findings:
            sig = f.rule_id or f.cwe_id or f.title.strip().lower()
            current_signatures.add((f.file_path, sig))

        resolved: List[Dict[str, Any]] = []
        now = datetime.now(timezone.utc)

        for pf in previous_findings:
            prev_sig = pf.rule_id or pf.cwe_id or pf.title.strip().lower()
            if (pf.file_path, prev_sig) not in current_signatures:
                # The issue was fixed in the new commit!
                pf.is_resolved = True
                pf.resolved_at = now
                pf.finding_status = "resolved"
                resolved.append({
                    "id": pf.id,
                    "title": pf.title,
                    "file_path": pf.file_path,
                    "line_start": pf.line_start,
                })

        if resolved:
            await session.commit()
            logger.info(f"Marked {len(resolved)} previous findings as resolved on PR {pull_request_id}")

        return resolved
