"""Review Policy and Inheritance Service (Issue #116)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.audit_log import AuditLog
from app.models.repository import Repository
from app.models.review_configuration import ReviewConfiguration
from app.models.user import User
from app.schemas.review_policy import (
    EffectivePolicyResponse,
    PolicyAuditHistoryItem,
    ReviewPolicyUpdate,
)

SYSTEM_DEFAULT_POLICY: Dict[str, Any] = {
    "provider": "gemini",
    "model_name": "gemini-2.5-pro",
    "severity_threshold": "medium",
    "ignore_patterns": [
        "*.min.js",
        "*.min.css",
        "*.lock",
        "node_modules/**",
        "dist/**",
        "build/**",
        "docs/**",
    ],
    "max_diff_size_kb": 500,
    "max_files_limit": 100,
    "auto_suggest_fixes": True,
    "generate_unit_tests": True,
    "rules_profile": "strict",
    "auto_review_enabled": True,
    "custom_instructions": None,
}


class ReviewPolicyService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _get_repository(self, repo_id: str) -> Repository:
        stmt = select(Repository).where(Repository.id == repo_id)
        res = await self.session.execute(stmt)
        repo = res.scalar_one_or_none()
        if not repo:
            raise NotFoundError("Repository", repo_id)
        return repo

    async def get_or_create_org_baseline(self, org_id: str) -> ReviewConfiguration:
        stmt = select(ReviewConfiguration).where(
            ReviewConfiguration.organization_id == org_id,
            ReviewConfiguration.repository_id.is_(None),
        )
        res = await self.session.execute(stmt)
        config = res.scalar_one_or_none()
        if not config:
            config = ReviewConfiguration(
                organization_id=org_id,
                repository_id=None,
                auto_review_enabled=SYSTEM_DEFAULT_POLICY["auto_review_enabled"],
                rules_profile=SYSTEM_DEFAULT_POLICY["rules_profile"],
                min_severity_to_comment=SYSTEM_DEFAULT_POLICY["severity_threshold"],
                ignore_paths=",".join(SYSTEM_DEFAULT_POLICY["ignore_patterns"]),
                max_files_limit=SYSTEM_DEFAULT_POLICY["max_files_limit"],
                max_diff_size_kb=SYSTEM_DEFAULT_POLICY["max_diff_size_kb"],
                auto_suggest_fixes=SYSTEM_DEFAULT_POLICY["auto_suggest_fixes"],
                generate_unit_tests=SYSTEM_DEFAULT_POLICY["generate_unit_tests"],
                ai_providers=SYSTEM_DEFAULT_POLICY["provider"],
                custom_instructions=SYSTEM_DEFAULT_POLICY["custom_instructions"],
                version=1,
            )
            self.session.add(config)
            await self.session.commit()
            await self.session.refresh(config)
        return config

    async def get_or_create_repo_config(
        self, repo_id: str, org_id: Optional[str] = None
    ) -> ReviewConfiguration:
        stmt = select(ReviewConfiguration).where(ReviewConfiguration.repository_id == repo_id)
        res = await self.session.execute(stmt)
        config = res.scalar_one_or_none()
        if not config:
            config = ReviewConfiguration(
                repository_id=repo_id,
                organization_id=org_id,
                auto_review_enabled=SYSTEM_DEFAULT_POLICY["auto_review_enabled"],
                rules_profile=SYSTEM_DEFAULT_POLICY["rules_profile"],
                min_severity_to_comment=SYSTEM_DEFAULT_POLICY["severity_threshold"],
                ignore_paths=",".join(SYSTEM_DEFAULT_POLICY["ignore_patterns"]),
                max_files_limit=SYSTEM_DEFAULT_POLICY["max_files_limit"],
                max_diff_size_kb=SYSTEM_DEFAULT_POLICY["max_diff_size_kb"],
                auto_suggest_fixes=SYSTEM_DEFAULT_POLICY["auto_suggest_fixes"],
                generate_unit_tests=SYSTEM_DEFAULT_POLICY["generate_unit_tests"],
                ai_providers=SYSTEM_DEFAULT_POLICY["provider"],
                custom_instructions=SYSTEM_DEFAULT_POLICY["custom_instructions"],
                version=1,
                overrides=json.dumps([]),
            )
            self.session.add(config)
            await self.session.commit()
            await self.session.refresh(config)
        return config

    def _config_to_policy_dict(self, cfg: Optional[ReviewConfiguration]) -> Dict[str, Any]:
        if not cfg:
            return dict(SYSTEM_DEFAULT_POLICY)

        ignore_list: List[str] = []
        if cfg.ignore_paths:
            ignore_list = [p.strip() for p in cfg.ignore_paths.split(",") if p.strip()]

        return {
            "provider": cfg.ai_providers or "gemini",
            "model_name": "gemini-2.5-pro",  # preset
            "severity_threshold": cfg.min_severity_to_comment or "medium",
            "ignore_patterns": ignore_list,
            "max_diff_size_kb": cfg.max_diff_size_kb if cfg.max_diff_size_kb is not None else 500,
            "max_files_limit": cfg.max_files_limit if cfg.max_files_limit is not None else 100,
            "auto_suggest_fixes": cfg.auto_suggest_fixes if cfg.auto_suggest_fixes is not None else True,
            "generate_unit_tests": cfg.generate_unit_tests if cfg.generate_unit_tests is not None else True,
            "rules_profile": cfg.rules_profile or "strict",
            "auto_review_enabled": cfg.auto_review_enabled if cfg.auto_review_enabled is not None else True,
            "custom_instructions": cfg.custom_instructions,
        }

    async def get_effective_policy(self, repo_id: str) -> EffectivePolicyResponse:
        repo = await self._get_repository(repo_id)
        org_id = repo.organization_id

        # 1. System Defaults
        sys_defaults = dict(SYSTEM_DEFAULT_POLICY)

        # 2. Organization Baseline
        org_cfg = None
        if org_id:
            stmt = select(ReviewConfiguration).where(
                ReviewConfiguration.organization_id == org_id,
                ReviewConfiguration.repository_id.is_(None),
            )
            res = await self.session.execute(stmt)
            org_cfg = res.scalar_one_or_none()

        org_baseline = self._config_to_policy_dict(org_cfg) if org_cfg else sys_defaults

        # 3. Repository Configuration
        repo_cfg = await self.get_or_create_repo_config(repo_id, org_id)
        repo_dict = self._config_to_policy_dict(repo_cfg)

        overridden_keys: List[str] = []
        if repo_cfg.overrides:
            try:
                overridden_keys = json.loads(repo_cfg.overrides)
            except Exception:
                overridden_keys = []

        # Resolve effective policy and provenance sources
        effective: Dict[str, Any] = {}
        sources: Dict[str, str] = {}
        repo_overrides_dict: Dict[str, Any] = {}

        for key in sys_defaults.keys():
            if key in overridden_keys:
                effective[key] = repo_dict[key]
                sources[key] = "repository"
                repo_overrides_dict[key] = repo_dict[key]
            elif org_cfg is not None:
                effective[key] = org_baseline[key]
                sources[key] = "organization"
            else:
                effective[key] = sys_defaults[key]
                sources[key] = "system_default"

        # Lookup updater user info if available
        updater_label = None
        if repo_cfg.last_updated_by_user_id:
            user_stmt = select(User).where(User.id == repo_cfg.last_updated_by_user_id)
            user_res = await self.session.execute(user_stmt)
            updater = user_res.scalar_one_or_none()
            if updater:
                updater_label = updater.email or updater.username

        return EffectivePolicyResponse(
            repository_id=repo_id,
            organization_id=org_id,
            version=repo_cfg.version,
            effective_policy=effective,
            sources=sources,
            repository_overrides=repo_overrides_dict,
            organization_baseline=org_baseline,
            updated_at=repo_cfg.updated_at or datetime.now(timezone.utc),
            updated_by=updater_label,
        )

    async def update_repository_policy(
        self,
        repo_id: str,
        data: ReviewPolicyUpdate,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> EffectivePolicyResponse:
        repo = await self._get_repository(repo_id)
        repo_cfg = await self.get_or_create_repo_config(repo_id, repo.organization_id)

        overridden_keys: List[str] = []
        if repo_cfg.overrides:
            try:
                overridden_keys = json.loads(repo_cfg.overrides)
            except Exception:
                overridden_keys = []

        changes: Dict[str, Any] = {}

        # Track changes and apply updates
        if data.provider is not None:
            old_val = repo_cfg.ai_providers
            repo_cfg.ai_providers = data.provider
            changes["provider"] = {"old": old_val, "new": data.provider}
            if "provider" not in overridden_keys:
                overridden_keys.append("provider")

        if data.severity_threshold is not None:
            old_val = repo_cfg.min_severity_to_comment
            repo_cfg.min_severity_to_comment = data.severity_threshold
            changes["severity_threshold"] = {"old": old_val, "new": data.severity_threshold}
            if "severity_threshold" not in overridden_keys:
                overridden_keys.append("severity_threshold")

        if data.ignore_patterns is not None:
            old_val = [p.strip() for p in (repo_cfg.ignore_paths or "").split(",") if p.strip()]
            repo_cfg.ignore_paths = ",".join(data.ignore_patterns)
            changes["ignore_patterns"] = {"old": old_val, "new": data.ignore_patterns}
            if "ignore_patterns" not in overridden_keys:
                overridden_keys.append("ignore_patterns")

        if data.max_diff_size_kb is not None:
            old_val = repo_cfg.max_diff_size_kb
            repo_cfg.max_diff_size_kb = data.max_diff_size_kb
            changes["max_diff_size_kb"] = {"old": old_val, "new": data.max_diff_size_kb}
            if "max_diff_size_kb" not in overridden_keys:
                overridden_keys.append("max_diff_size_kb")

        if data.max_files_limit is not None:
            old_val = repo_cfg.max_files_limit
            repo_cfg.max_files_limit = data.max_files_limit
            changes["max_files_limit"] = {"old": old_val, "new": data.max_files_limit}
            if "max_files_limit" not in overridden_keys:
                overridden_keys.append("max_files_limit")

        if data.auto_suggest_fixes is not None:
            old_val = repo_cfg.auto_suggest_fixes
            repo_cfg.auto_suggest_fixes = data.auto_suggest_fixes
            changes["auto_suggest_fixes"] = {"old": old_val, "new": data.auto_suggest_fixes}
            if "auto_suggest_fixes" not in overridden_keys:
                overridden_keys.append("auto_suggest_fixes")

        if data.generate_unit_tests is not None:
            old_val = repo_cfg.generate_unit_tests
            repo_cfg.generate_unit_tests = data.generate_unit_tests
            changes["generate_unit_tests"] = {"old": old_val, "new": data.generate_unit_tests}
            if "generate_unit_tests" not in overridden_keys:
                overridden_keys.append("generate_unit_tests")

        if data.rules_profile is not None:
            old_val = repo_cfg.rules_profile
            repo_cfg.rules_profile = data.rules_profile
            changes["rules_profile"] = {"old": old_val, "new": data.rules_profile}
            if "rules_profile" not in overridden_keys:
                overridden_keys.append("rules_profile")

        if data.auto_review_enabled is not None:
            old_val = repo_cfg.auto_review_enabled
            repo_cfg.auto_review_enabled = data.auto_review_enabled
            changes["auto_review_enabled"] = {"old": old_val, "new": data.auto_review_enabled}
            if "auto_review_enabled" not in overridden_keys:
                overridden_keys.append("auto_review_enabled")

        if data.custom_instructions is not None:
            old_val = repo_cfg.custom_instructions
            repo_cfg.custom_instructions = data.custom_instructions
            changes["custom_instructions"] = {"old": old_val, "new": data.custom_instructions}
            if "custom_instructions" not in overridden_keys:
                overridden_keys.append("custom_instructions")

        # Increment version and update metadata
        previous_version = repo_cfg.version
        repo_cfg.version = previous_version + 1
        repo_cfg.overrides = json.dumps(overridden_keys)
        repo_cfg.last_updated_by_user_id = user_id
        self.session.add(repo_cfg)

        # Record audit log entry
        audit_details = {
            "previous_version": previous_version,
            "new_version": repo_cfg.version,
            "changes": changes,
            "overridden_keys": overridden_keys,
            "actor_email": user_email,
        }
        audit_entry = AuditLog(
            organization_id=repo.organization_id,
            user_id=user_id,
            action="review_policy.update",
            resource_type="repository_policy",
            resource_id=repo_id,
            details=json.dumps(audit_details),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.session.add(audit_entry)

        await self.session.commit()
        await self.session.refresh(repo_cfg)

        return await self.get_effective_policy(repo_id)

    async def reset_repository_policy(
        self,
        repo_id: str,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> EffectivePolicyResponse:
        repo = await self._get_repository(repo_id)
        repo_cfg = await self.get_or_create_repo_config(repo_id, repo.organization_id)

        previous_version = repo_cfg.version
        previous_overrides = []
        if repo_cfg.overrides:
            try:
                previous_overrides = json.loads(repo_cfg.overrides)
            except Exception:
                previous_overrides = []

        # Reset overrides to empty list
        repo_cfg.overrides = json.dumps([])
        repo_cfg.version = previous_version + 1
        repo_cfg.last_updated_by_user_id = user_id

        self.session.add(repo_cfg)

        # Record reset audit log entry
        audit_details = {
            "previous_version": previous_version,
            "new_version": repo_cfg.version,
            "cleared_overrides": previous_overrides,
            "actor_email": user_email,
            "action_type": "reset_to_organization_baseline",
        }
        audit_entry = AuditLog(
            organization_id=repo.organization_id,
            user_id=user_id,
            action="review_policy.reset",
            resource_type="repository_policy",
            resource_id=repo_id,
            details=json.dumps(audit_details),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.session.add(audit_entry)

        await self.session.commit()
        await self.session.refresh(repo_cfg)

        return await self.get_effective_policy(repo_id)

    async def get_policy_history(
        self, repo_id: str, limit: int = 50
    ) -> List[PolicyAuditHistoryItem]:
        await self._get_repository(repo_id)

        stmt = (
            select(AuditLog)
            .where(
                AuditLog.resource_type == "repository_policy",
                AuditLog.resource_id == repo_id,
            )
            .order_by(desc(AuditLog.created_at))
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        logs = res.scalars().all()

        history_items: List[PolicyAuditHistoryItem] = []
        for log in logs:
            parsed_details = {}
            if log.details:
                try:
                    parsed_details = json.loads(log.details)
                except Exception:
                    parsed_details = {"raw": log.details}

            version = parsed_details.get("new_version", 1)
            changes = parsed_details.get("changes", {})
            actor_email = parsed_details.get("actor_email")

            history_items.append(
                PolicyAuditHistoryItem(
                    id=log.id,
                    action=log.action,
                    version=version,
                    actor_id=log.user_id,
                    actor_email=actor_email,
                    changes=changes,
                    created_at=log.created_at,
                )
            )

        return history_items
