"""GitHub Webhook Ingestion Service."""

import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.logging import logger
from app.integrations.github import github_service
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_job import ReviewJob
from app.models.webhook_delivery import WebhookDelivery


class WebhookService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def is_duplicate_delivery(self, delivery_id: str) -> bool:
        """Check if delivery ID has already been recorded."""
        stmt = select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none() is not None

    async def record_delivery(
        self,
        delivery_id: str,
        event_type: str,
        action: Optional[str],
        payload: Dict[str, Any],
        status: str = "processing",
    ) -> WebhookDelivery:
        """Record the initial webhook delivery for deduplication and audit."""
        delivery = WebhookDelivery(
            delivery_id=delivery_id,
            event_type=event_type,
            action=action,
            status=status,
            payload=json.dumps(payload),
        )
        self.session.add(delivery)
        await self.session.commit()
        await self.session.refresh(delivery)
        return delivery

    async def update_delivery_status(self, delivery_id: str, status: str) -> None:
        stmt = (
            update(WebhookDelivery)
            .where(WebhookDelivery.delivery_id == delivery_id)
            .values(status=status)
        )
        await self.session.execute(stmt)
        await self.session.commit()

    async def get_or_create_organization(self, login: str, org_name: Optional[str] = None) -> Organization:
        slug = login.lower()
        stmt = select(Organization).where(Organization.slug == slug)
        res = await self.session.execute(stmt)
        org = res.scalar_one_or_none()
        if not org:
            try:
                org = Organization(
                    name=org_name or login,
                    slug=slug,
                    billing_plan="free",
                    is_active=True,
                )
                self.session.add(org)
                await self.session.flush()
            except Exception:
                res = await self.session.execute(stmt)
                org = res.scalar_one_or_none()
                if not org:
                    raise
        return org

    async def prune_expired_deliveries(self, days: int = 30) -> int:
        """Automated maintenance deleting webhook deliveries older than retention limit."""
        from app.repositories.webhook_repository import WebhookRepository
        repo = WebhookRepository(self.session)
        return await repo.prune_expired_webhook_deliveries(days=days)

    async def process_webhook(
        self,
        event_type: str,
        payload_bytes: bytes,
        signature_header: Optional[str],
        delivery_id: str,
        timestamp_header: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Verify signature, enforce replay defense, enforce idempotency, and route event."""
        # 1. Verify HMAC-SHA256 signature
        if not github_service.verify_webhook_signature(payload_bytes, signature_header):
            logger.warning("Rejected webhook: Invalid or missing HMAC signature.")
            raise AuthenticationError("Invalid or missing GitHub webhook signature.")

        # 2. Check Idempotency via Delivery ID
        if await self.is_duplicate_delivery(delivery_id):
            logger.info(f"Duplicate webhook delivery ignored: {delivery_id}")
            return {
                "status": "ignored",
                "reason": "duplicate_delivery",
                "delivery_id": delivery_id,
            }

        # 3. Parse JSON payload
        try:
            payload = json.loads(payload_bytes.decode("utf-8"))
        except Exception as e:
            logger.error(f"Failed to parse webhook JSON for delivery {delivery_id}: {e}")
            raise ValueError("Malformed JSON payload in webhook.")

        # 4. Enforce Replay Defense TTL: reject delivery if timestamp is older than 10 minutes
        timestamp_val = (
            timestamp_header
            or payload.get("timestamp")
            or (payload.get("head_commit", {}).get("timestamp") if isinstance(payload.get("head_commit"), dict) else None)
            or (payload.get("pull_request", {}).get("updated_at") if isinstance(payload.get("pull_request"), dict) else None)
            or (payload.get("repository", {}).get("updated_at") if isinstance(payload.get("repository"), dict) else None)
        )
        if timestamp_val:
            ts_epoch = None
            try:
                if isinstance(timestamp_val, (int, float)):
                    ts_epoch = float(timestamp_val)
                    if ts_epoch > 1e11:
                        ts_epoch /= 1000.0
                elif isinstance(timestamp_val, str):
                    if timestamp_val.isdigit():
                        ts_epoch = float(timestamp_val)
                        if ts_epoch > 1e11:
                            ts_epoch /= 1000.0
                    else:
                        dt = datetime.fromisoformat(timestamp_val.replace("Z", "+00:00"))
                        ts_epoch = dt.timestamp()
            except Exception:
                pass

            if ts_epoch is not None:
                now_epoch = datetime.now(timezone.utc).timestamp()
                age = now_epoch - ts_epoch
                if age > settings.WEBHOOK_MAX_AGE_SECONDS:
                    logger.warning(
                        f"Rejected stale webhook delivery {delivery_id}: age {age:.1f}s exceeds "
                        f"{settings.WEBHOOK_MAX_AGE_SECONDS}s TTL."
                    )
                    raise ValueError("DELIVERY_STALE")

        action = payload.get("action")

        # 5. Record delivery as processing
        await self.record_delivery(delivery_id, event_type, action, payload, status="processing")

        try:
            # Enforce per-repository and per-organization rate limits (Issue #108)
            repo_data = payload.get("repository")
            if isinstance(repo_data, dict):
                repo_identifier = str(repo_data.get("id") or repo_data.get("full_name") or "")
                if repo_identifier:
                    from app.core.rate_limiter import check_repository_rate_limit
                    check_repository_rate_limit(repo_identifier)

            org_data = payload.get("organization")
            if isinstance(org_data, dict):
                org_identifier = str(org_data.get("id") or org_data.get("login") or "")
                if org_identifier:
                    from app.core.rate_limiter import check_account_rate_limit
                    check_account_rate_limit(org_identifier)

            result = await self._route_event(event_type, action, payload)
            await self.update_delivery_status(delivery_id, "processed")
            return {
                "status": "success",
                "delivery_id": delivery_id,
                "event": event_type,
                "action": action,
                "details": result,
            }
        except Exception as e:
            logger.error(f"Error processing webhook {delivery_id} ({event_type}.{action}): {e}", exc_info=True)
            await self.update_delivery_status(delivery_id, "failed")
            raise

    async def _route_event(self, event_type: str, action: Optional[str], payload: Dict[str, Any]) -> Dict[str, Any]:
        if event_type == "ping":
            return {"message": "pong", "zen": payload.get("zen")}
        elif event_type == "installation":
            return await self._handle_installation_event(action, payload)
        elif event_type == "pull_request":
            return await self._handle_pull_request_event(action, payload)
        else:
            logger.info(f"Unhandled webhook event type: {event_type}.{action}")
            return {"status": "unhandled_event"}

    async def _handle_installation_event(self, action: Optional[str], payload: Dict[str, Any]) -> Dict[str, Any]:
        installation_data = payload.get("installation", {})
        installation_id = installation_data.get("id")
        if not installation_id:
            return {"error": "missing installation id"}

        if action == "created":
            account = installation_data.get("account", {})
            account_login = account.get("login", "unknown")
            account_type = account.get("type", "Organization")
            repo_selection = installation_data.get("repository_selection", "all")

            org = await self.get_or_create_organization(account_login)

            # Upsert Installation
            stmt = select(GitHubInstallation).where(GitHubInstallation.installation_id == installation_id)
            res = await self.session.execute(stmt)
            install = res.scalar_one_or_none()

            if install:
                install.is_active = True
                install.repository_selection = repo_selection
                install.organization_id = org.id
            else:
                install = GitHubInstallation(
                    installation_id=installation_id,
                    organization_id=org.id,
                    account_login=account_login,
                    account_type=account_type,
                    repository_selection=repo_selection,
                    is_active=True,
                )
                self.session.add(install)

            await self.session.flush()

            # Sync repositories provided in payload
            synced_repos = 0
            for repo_dict in payload.get("repositories", []):
                repo_gh_id = repo_dict.get("id")
                repo_full_name = repo_dict.get("full_name")
                repo_name = repo_dict.get("name")
                is_priv = repo_dict.get("private", False)

                repo_stmt = select(Repository).where(Repository.github_repo_id == repo_gh_id)
                r_res = await self.session.execute(repo_stmt)
                existing_repo = r_res.scalar_one_or_none()

                if existing_repo:
                    existing_repo.is_active = True
                    existing_repo.installation_id = install.id
                else:
                    new_repo = Repository(
                        github_repo_id=repo_gh_id,
                        organization_id=org.id,
                        installation_id=install.id,
                        name=repo_name,
                        full_name=repo_full_name,
                        owner_login=account_login,
                        is_private=is_priv,
                        default_branch="main",
                        is_active=True,
                    )
                    self.session.add(new_repo)
                synced_repos += 1

            await self.session.commit()
            return {"installation_id": installation_id, "account": account_login, "repositories_synced": synced_repos}

        elif action == "deleted":
            stmt = select(GitHubInstallation).where(GitHubInstallation.installation_id == installation_id)
            res = await self.session.execute(stmt)
            install = res.scalar_one_or_none()
            if install:
                install.is_active = False
                # Deactivate connected repositories
                await self.session.execute(
                    update(Repository)
                    .where(Repository.installation_id == install.id)
                    .values(is_active=False)
                )
                await self.session.commit()
                return {"installation_id": installation_id, "status": "deactivated"}
            return {"installation_id": installation_id, "status": "not_found"}

        elif action == "suspend":
            await self.session.execute(
                update(GitHubInstallation)
                .where(GitHubInstallation.installation_id == installation_id)
                .values(is_active=False)
            )
            await self.session.commit()
            return {"installation_id": installation_id, "status": "suspended"}

        elif action == "unsuspend":
            await self.session.execute(
                update(GitHubInstallation)
                .where(GitHubInstallation.installation_id == installation_id)
                .values(is_active=True)
            )
            await self.session.commit()
            return {"installation_id": installation_id, "status": "unsuspended"}

        return {"installation_id": installation_id, "action": action}

    async def _handle_pull_request_event(self, action: Optional[str], payload: Dict[str, Any]) -> Dict[str, Any]:
        repo_data = payload.get("repository", {})
        pr_data = payload.get("pull_request", {})

        if not repo_data or not pr_data:
            return {"error": "Missing repository or pull request object"}

        repo_gh_id = repo_data.get("id")
        repo_full_name = repo_data.get("full_name")
        pr_number = pr_data.get("number")
        head_sha = pr_data.get("head", {}).get("sha")
        base_sha = pr_data.get("base", {}).get("sha")
        source_branch = pr_data.get("head", {}).get("ref")
        target_branch = pr_data.get("base", {}).get("ref")
        author_login = pr_data.get("user", {}).get("login", "unknown")
        title = pr_data.get("title", "")

        # 1. Ensure Repository exists
        stmt = select(Repository).where(Repository.github_repo_id == repo_gh_id)
        res = await self.session.execute(stmt)
        repo = res.scalar_one_or_none()

        if not repo:
            # Fallback or installation-linked repository creation
            owner_login = repo_data.get("owner", {}).get("login", "unknown")
            org = await self.get_or_create_organization(owner_login)

            installation_id_int = payload.get("installation", {}).get("id")
            db_install_id = None
            if installation_id_int:
                i_stmt = select(GitHubInstallation).where(GitHubInstallation.installation_id == installation_id_int)
                i_res = await self.session.execute(i_stmt)
                db_install = i_res.scalar_one_or_none()
                if db_install:
                    db_install_id = db_install.id

            repo = Repository(
                github_repo_id=repo_gh_id,
                organization_id=org.id,
                installation_id=db_install_id,
                name=repo_data.get("name", ""),
                full_name=repo_full_name,
                owner_login=owner_login,
                is_private=repo_data.get("private", False),
                default_branch=repo_data.get("default_branch", "main"),
                is_active=True,
            )
            try:
                self.session.add(repo)
                await self.session.flush()
            except Exception:
                res = await self.session.execute(stmt)
                repo = res.scalar_one_or_none()
                if not repo:
                    raise

        # 2. Handle PR actions
        if action in ("opened", "synchronize", "reopened"):
            pr_stmt = select(PullRequest).where(
                PullRequest.repository_id == repo.id,
                PullRequest.pr_number == pr_number,
            )
            pr_res = await self.session.execute(pr_stmt)
            pr = pr_res.scalar_one_or_none()

            if pr:
                pr.title = title
                pr.state = "open"
                pr.head_sha = head_sha
                pr.base_sha = base_sha
                pr.source_branch = source_branch
                pr.target_branch = target_branch
                pr.diff_url = pr_data.get("diff_url")
            else:
                pr = PullRequest(
                    repository_id=repo.id,
                    github_pr_id=pr_data.get("id"),
                    pr_number=pr_number,
                    title=title,
                    author_login=author_login,
                    source_branch=source_branch,
                    target_branch=target_branch,
                    state="open",
                    head_sha=head_sha,
                    base_sha=base_sha,
                    diff_url=pr_data.get("diff_url"),
                )
                self.session.add(pr)

            await self.session.flush()

            # 3. Idempotent Review and ReviewJob creation (avoid duplicates for identical commit_sha)
            review_stmt = select(Review).where(
                Review.pull_request_id == pr.id,
                Review.commit_sha == head_sha,
            )
            review_res = await self.session.execute(review_stmt)
            existing_review = review_res.scalar_one_or_none()

            created_job = False
            if not existing_review:
                review = Review(
                    pull_request_id=pr.id,
                    repository_id=repo.id,
                    commit_sha=head_sha,
                    status="pending",
                )
                self.session.add(review)
                await self.session.flush()

                job = ReviewJob(
                    repository_id=repo.id,
                    pull_request_id=pr.id,
                    review_id=review.id,
                    status="queued",
                )
                self.session.add(job)
                created_job = True

            await self.session.commit()

            # 4. Dispatch background review job execution to publish review to GitHub
            if created_job and job:
                dispatched_celery = False
                # Attempt Celery worker dispatch if explicitly enabled or in hosted UAT/production container
                if settings.USE_CELERY and settings.ENVIRONMENT in ("uat", "production", "prod"):
                    try:
                        from app.workers.tasks import process_review_job
                        process_review_job.delay(job.id, repo.id, pr.id)
                        dispatched_celery = True
                        logger.info(f"Dispatched review job {job.id} to Celery background worker.")
                    except Exception as exc:
                        logger.warning(f"Failed to dispatch to Celery worker: {exc}. Falling back to asyncio.")

                if not dispatched_celery:
                    import asyncio

                    from app.core.database import AsyncSessionLocal

                    async def _run_publisher(j_id: str):
                        try:
                            async with AsyncSessionLocal() as bg_session:
                                from app.services.github_review_publisher import GitHubReviewPublisher
                                publisher = GitHubReviewPublisher(bg_session)
                                await publisher.execute_review_job(j_id)
                        except Exception as exc:
                            logger.error(f"Background review publisher error for job {j_id}: {exc}", exc_info=True)

                    asyncio.create_task(_run_publisher(job.id))

            return {
                "repository": repo_full_name,
                "pr_number": pr_number,
                "action": action,
                "head_sha": head_sha,
                "job_enqueued": created_job,
            }

        elif action == "closed":
            pr_stmt = select(PullRequest).where(
                PullRequest.repository_id == repo.id,
                PullRequest.pr_number == pr_number,
            )
            pr_res = await self.session.execute(pr_stmt)
            pr = pr_res.scalar_one_or_none()

            if pr:
                is_merged = pr_data.get("merged", False)
                pr.state = "merged" if is_merged else "closed"
                await self.session.commit()
                return {
                    "repository": repo_full_name,
                    "pr_number": pr_number,
                    "state": pr.state,
                }
            return {"repository": repo_full_name, "pr_number": pr_number, "status": "not_found"}

        return {"repository": repo_full_name, "pr_number": pr_number, "action": action}
