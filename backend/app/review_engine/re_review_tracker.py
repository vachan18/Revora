"""Incremental re-review: finding identity reconciliation and comment dedupe (Issue #115).

``FindingReconciler`` links the findings of one review to the pull request's
``FindingIdentity`` rows and classifies each one as new, recurring, reopened, or
suppressed. It resolves an open identity only when its file was actually re-analysed
in this review, so findings in files untouched since the last review are carried over
rather than wrongly resolved.

``ReReviewTracker`` keeps the legacy fingerprint-marker scrape used to avoid
re-posting comments that were published before finding identities existed.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Set

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.finding_identity import FindingIdentity
from app.models.pull_request import PullRequest
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.review_engine.finding_identity import match_identities
from app.review_engine.schemas import EngineFinding

SCOPE_FULL = "full"
SCOPE_INCREMENTAL = "incremental"

STATE_NEW = "new"
STATE_RECURRING = "recurring"
STATE_REOPENED = "reopened"
STATE_SUPPRESSED = "suppressed"
STATE_CARRIED = "carried"

DISMISSED_STATUS = "dismissed_false_positive"


class SupersededReviewError(Exception):
    """The review's commit is no longer the pull request head; its results must not be applied."""


@dataclass
class ReviewScope:
    """What a review re-analysed.

    ``reviewed_paths`` are the files analysed in this run (ignored for a full review).
    ``removed_paths`` are files deleted or renamed away since the base review.
    ``renames`` maps a new path to its previous path.
    """

    mode: str = SCOPE_FULL
    reviewed_paths: Set[str] = field(default_factory=set)
    removed_paths: Set[str] = field(default_factory=set)
    renames: Dict[str, str] = field(default_factory=dict)
    base_review_id: Optional[str] = None
    base_commit_sha: Optional[str] = None

    def covers(self, path: str) -> bool:
        if self.mode == SCOPE_FULL:
            return True
        return path in self.reviewed_paths or path in self.removed_paths


@dataclass
class ReconciliationResult:
    new_count: int = 0
    recurring_count: int = 0
    reopened_count: int = 0
    suppressed_count: int = 0
    carried_count: int = 0
    resolved: List[Dict[str, Any]] = field(default_factory=list)
    recurring: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "new_count": self.new_count,
            "recurring_count": self.recurring_count,
            "reopened_count": self.reopened_count,
            "suppressed_count": self.suppressed_count,
            "carried_count": self.carried_count,
            "resolved": self.resolved,
            "recurring": self.recurring,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReconciliationResult":
        return cls(
            new_count=int(data.get("new_count", 0)),
            recurring_count=int(data.get("recurring_count", 0)),
            reopened_count=int(data.get("reopened_count", 0)),
            suppressed_count=int(data.get("suppressed_count", 0)),
            carried_count=int(data.get("carried_count", 0)),
            resolved=list(data.get("resolved", [])),
            recurring=list(data.get("recurring", [])),
        )


def _identity_summary(ident: FindingIdentity) -> Dict[str, Any]:
    return {
        "identity_id": ident.id,
        "title": ident.title,
        "file_path": ident.file_path,
        "line_start": ident.line_start,
        "severity": ident.severity,
        "category": ident.category,
    }


class FindingReconciler:
    """Applies one review's findings to the pull request's finding identities, exactly once."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def reconcile(
        self,
        *,
        review: Review,
        findings: List[EngineFinding],
        scope: ReviewScope,
    ) -> ReconciliationResult:
        """Reconcile inside one transaction. The caller commits (together with the snapshot).

        Serialized per pull request by locking the pull request row, so two reviews of the
        same PR cannot interleave identity updates. A review whose commit is no longer the
        PR head raises ``SupersededReviewError`` and changes nothing.
        """
        pr = (
            await self.session.execute(
                select(PullRequest)
                .where(PullRequest.id == review.pull_request_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        if pr.head_sha and pr.head_sha != review.commit_sha:
            raise SupersededReviewError(review.id)

        now = datetime.now(timezone.utc)
        identities = list(
            (
                await self.session.execute(
                    select(FindingIdentity).where(FindingIdentity.pull_request_id == pr.id)
                )
            ).scalars()
        )
        rows_by_fp: Dict[str, ReviewFinding] = {
            row.fingerprint: row
            for row in (
                await self.session.execute(select(ReviewFinding).where(ReviewFinding.review_id == review.id))
            ).scalars()
            if row.fingerprint
        }

        matches: Dict[int, FindingIdentity]
        matches, _unmatched = match_identities(findings, identities, scope.renames)
        result = ReconciliationResult()
        matched_ids: Set[str] = set()

        for f in findings:
            ident = matches.get(id(f))
            if ident is None:
                ident = FindingIdentity(
                    pull_request_id=pr.id,
                    repository_id=review.repository_id,
                    fingerprint=f.fingerprint or "",
                    status="open",
                    first_seen_review_id=review.id,
                    first_seen_commit_sha=review.commit_sha,
                    reopened_count=0,
                    github_resolution_state="none",
                )
                self._apply_location(ident, f)
                self.session.add(ident)
                await self.session.flush()
                state = STATE_NEW
                result.new_count += 1
            else:
                if ident.status == "suppressed":
                    state = STATE_SUPPRESSED
                    result.suppressed_count += 1
                elif ident.status == "resolved":
                    state = STATE_REOPENED
                    result.reopened_count += 1
                    ident.status = "open"
                    ident.reopened_count = (ident.reopened_count or 0) + 1
                    ident.resolved_review_id = None
                    ident.resolved_commit_sha = None
                    ident.resolved_at = None
                    # The old thread was resolved; a reopened finding gets a fresh comment.
                    ident.github_comment_id = None
                    ident.github_thread_node_id = None
                    ident.github_resolution_state = "none"
                else:
                    state = STATE_RECURRING
                    result.recurring_count += 1
                    result.recurring.append(_identity_summary(ident))
                ident.fingerprint = f.fingerprint or ident.fingerprint
                self._apply_location(ident, f)

            ident.last_seen_review_id = review.id
            ident.last_seen_commit_sha = review.commit_sha
            matched_ids.add(ident.id)
            f.identity_id = ident.id
            f.occurrence_state = state

            row = rows_by_fp.get(f.fingerprint or "")
            if row is not None:
                row.identity_id = ident.id
                row.occurrence_state = state
                if state == STATE_SUPPRESSED:
                    row.finding_status = DISMISSED_STATUS
                    row.is_resolved = True
                    row.resolved_at = now
                    row.dismissal_reason = await self._previous_dismissal_reason(ident.id) or row.dismissal_reason

        for ident in identities:
            if ident.id in matched_ids or ident.status == "resolved":
                continue
            if not scope.covers(ident.file_path):
                # File untouched since the base review: the finding still stands. Carry its latest
                # occurrence into this review so the review shows every open finding at this commit.
                carried = await self._carry_forward(ident, review)
                if ident.status == "open":
                    result.carried_count += 1
                    if carried is not None:
                        review.total_findings = (review.total_findings or 0) + 1
                        if carried.severity == "critical":
                            review.critical_findings = (review.critical_findings or 0) + 1
                        elif carried.severity == "high":
                            review.high_findings = (review.high_findings or 0) + 1
                continue
            if ident.status != "open":
                # A suppressed finding no longer detected stays suppressed (and stays quiet if it returns).
                continue
            ident.status = "resolved"
            ident.resolved_review_id = review.id
            ident.resolved_commit_sha = review.commit_sha
            ident.resolved_at = now
            await self._resolve_occurrences(ident.id, now)
            result.resolved.append(_identity_summary(ident))

        review.review_scope = scope.mode
        review.base_review_id = scope.base_review_id
        review.base_commit_sha = scope.base_commit_sha
        review.new_findings_count = result.new_count
        review.recurring_findings_count = result.recurring_count
        review.resolved_findings_count = len(result.resolved)
        review.reopened_findings_count = result.reopened_count
        await self.session.flush()

        logger.info(
            "findings_reconciled review_id=%s scope=%s new=%s recurring=%s reopened=%s resolved=%s suppressed=%s carried=%s",
            review.id,
            scope.mode,
            result.new_count,
            result.recurring_count,
            result.reopened_count,
            len(result.resolved),
            result.suppressed_count,
            result.carried_count,
        )
        return result

    @staticmethod
    def _apply_location(ident: FindingIdentity, f: EngineFinding) -> None:
        ident.anchor_hash = f.anchor_hash
        ident.file_path = f.file_path
        ident.line_start = f.line_start
        ident.line_end = f.line_end
        ident.category = str(getattr(f.category, "value", f.category))
        ident.severity = str(getattr(f.severity, "value", f.severity))
        ident.title = (f.title or "")[:255]

    async def _carry_forward(self, ident: FindingIdentity, review: Review) -> Optional[ReviewFinding]:
        latest = (
            await self.session.execute(
                select(ReviewFinding)
                .where(ReviewFinding.identity_id == ident.id, ReviewFinding.review_id != review.id)
                .order_by(ReviewFinding.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest is None:
            return None
        clone = ReviewFinding(
            review_id=review.id,
            repository_id=latest.repository_id,
            file_path=latest.file_path,
            line_start=latest.line_start,
            line_end=latest.line_end,
            severity=latest.severity,
            category=latest.category,
            title=latest.title,
            message=latest.message,
            remediation_snippet=latest.remediation_snippet,
            confidence_score=latest.confidence_score,
            is_resolved=latest.is_resolved,
            resolved_at=latest.resolved_at,
            source=latest.source,
            rule_id=latest.rule_id,
            cwe_id=latest.cwe_id,
            owasp_category=latest.owasp_category,
            finding_status=latest.finding_status,
            dismissal_reason=latest.dismissal_reason,
            ai_provider=latest.ai_provider,
            ai_model=latest.ai_model,
            github_comment_id=ident.github_comment_id,
            fingerprint=ident.fingerprint,
            anchor_hash=ident.anchor_hash,
            identity_id=ident.id,
            occurrence_state=STATE_CARRIED if ident.status == "open" else STATE_SUPPRESSED,
        )
        self.session.add(clone)
        return clone

    async def _resolve_occurrences(self, identity_id: str, now: datetime) -> None:
        rows: Iterable[ReviewFinding] = (
            await self.session.execute(
                select(ReviewFinding).where(
                    ReviewFinding.identity_id == identity_id,
                    ReviewFinding.is_resolved.is_(False),
                )
            )
        ).scalars()
        for row in rows:
            row.is_resolved = True
            row.resolved_at = now
            row.finding_status = "resolved"

    async def _previous_dismissal_reason(self, identity_id: str) -> Optional[str]:
        return (
            await self.session.execute(
                select(ReviewFinding.dismissal_reason)
                .where(
                    ReviewFinding.identity_id == identity_id,
                    ReviewFinding.finding_status == DISMISSED_STATUS,
                    ReviewFinding.dismissal_reason.is_not(None),
                )
                .order_by(ReviewFinding.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()


class ReReviewTracker:
    """Legacy fingerprint-marker scrape for comments posted before finding identities existed."""

    FINGERPRINT_REGEX = re.compile(r"<!--\s*revora-fingerprint:\s*([^\s>]+)\s*-->")

    @classmethod
    def extract_existing_fingerprints(cls, existing_comments: List[Dict[str, Any]]) -> Set[str]:
        """Extract all REVORA fingerprints from existing GitHub review comments."""
        fingerprints: Set[str] = set()
        for c in existing_comments:
            body = c.get("body", "") or ""
            match = cls.FINGERPRINT_REGEX.search(body)
            if match:
                fingerprints.add(match.group(1).strip())
        return fingerprints
