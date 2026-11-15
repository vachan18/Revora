"""Centralized Security Audit Service (Cycle 5, Section 2)."""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog

SENSITIVE_KEYS = {
    "password",
    "secret",
    "token",
    "api_key",
    "access_token",
    "refresh_token",
    "authorization",
    "credentials",
    "hashed_password",
    "private_key",
    "webhook_secret",
}


def sanitize_audit_details(data: Optional[Dict[str, Any]]) -> Optional[str]:
    """Recursively scrub secrets and sensitive credentials from audit metadata before persistence."""
    if not data:
        return None

    def _scrub(item: Any) -> Any:
        if isinstance(item, dict):
            cleaned = {}
            for k, v in item.items():
                if isinstance(v, (dict, list)):
                    cleaned[k] = _scrub(v)
                elif any(sens in k.lower() for sens in SENSITIVE_KEYS):
                    cleaned[k] = "[REDACTED]"
                else:
                    cleaned[k] = _scrub(v)
            return cleaned
        elif isinstance(item, list):
            return [_scrub(x) for x in item]
        return item

    scrubbed = _scrub(data)
    try:
        return json.dumps(scrubbed)
    except Exception:
        return json.dumps({"raw": str(scrubbed)})


class AuditService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def record_event(
        self,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        organization_id: Optional[str] = None,
        user_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Create and persist an immutable, sanitized audit log entry."""
        sanitized_details_json = sanitize_audit_details(details)

        log = AuditLog(
            organization_id=organization_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=sanitized_details_json,
            ip_address=ip_address,
            user_agent=user_agent[:500] if user_agent else None,
        )
        self.session.add(log)
        await self.session.commit()
        await self.session.refresh(log)
        return log

    async def list_logs(
        self,
        organization_id: Optional[str] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[AuditLog], int]:
        """Query audit trail with tenant isolation and date filtering."""
        query = select(AuditLog)

        if organization_id:
            query = query.where(AuditLog.organization_id == organization_id)
        if action:
            query = query.where(AuditLog.action == action)
        if resource_type:
            query = query.where(AuditLog.resource_type == resource_type)
        if date_from:
            query = query.where(AuditLog.created_at >= date_from)
        if date_to:
            query = query.where(AuditLog.created_at <= date_to)

        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar_one() or 0

        paginated = query.order_by(desc(AuditLog.created_at)).offset(skip).limit(limit)
        items = (await self.session.execute(paginated)).scalars().all()

        return list(items), total
