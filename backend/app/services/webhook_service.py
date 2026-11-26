"""GitHub Webhook Ingestion Service."""

import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.logging import logger
from app.core.sanitizer import sanitize_log_value
from app.integrations.github import github_service
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.webhook_delivery import WebhookDelivery


class DuplicateDeliveryError(Exception):
    """Another request recorded this delivery id first."""


class WebhookService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def is_duplicate_delivery(self, delivery_id: str) -> bool:
        """Check if delivery ID has already been handled.

        A delivery that previously ended ``failed`` is not a duplicate: GitHub redelivery must be able to
        retry it. Downstream work (review/job creation) is idempotent, so reprocessing is safe.
        """
        stmt = select(WebhookDelivery.status).where(WebhookDelivery.delivery_id == delivery_id)
        res = await self.session.execute(stmt)
        status = res.scalar_one_or_none()
        return status is not None and status != "failed"

    async def record_delivery(
        self,
        delivery_id: str,
        event_type: str,
        action: Optional[str],
        payload: Dict[str, Any],
        status: str = "processing",
        error_message: Optional[str] = None,
    ) -> WebhookDelivery:
        """Record the initial webhook delivery for deduplication and audit.

        Raises ``DuplicateDeliveryError`` if a concurrent request recorded the same delivery first.
        """
        previous = (
            await self.session.execute(select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id))
        ).scalar_one_or_none()
        if previous is not None and previous.status == "failed":
            previous.status = status
            previous.error_message = error_message
            previous.payload = json.dumps(payload)
            await self.session.commit()
            await self.session.refresh(previous)
            return previous

        delivery = WebhookDelivery(
            delivery_id=delivery_id,
            event_type=event_type,
            action=action,
            status=status,
            payload=json.dumps(payload),
            error_message=error_message,
        )
        self.session.add(delivery)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DuplicateDeliveryError(delivery_id) from exc
        await self.session.refresh(delivery)
        return delivery

    async def update_delivery_status(self, delivery_id: str, status: str, error_message: Optional[str] = None) -> None:
        values: Dict[str, Any] = {"status": status}
        if error_message is not None:
            values["error_message"] = error_message
        stmt = update(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id).values(**values)
        await self.session.execute(stmt)
        await self.session.commit()

    async def get_or_create_organization(self, login: str, org_name: Optional[str] = None) -> Organization:
        slug = login.lower()
        stmt = select(Organization).where(Organization.slug == slug)
        res = await self.session.execute(stmt)
        org = res.scalar_one_or_none()
        if not org:
            try:
                # Savepoint: losing a concurrent insert race must not poison the surrounding transaction.
                async with self.session.begin_nested():
                    org = Organization(
                        name=org_name or login,
                        slug=slug,
                        billing_plan="free",
                        is_active=True,
                    )
                    self.session.add(org)
            except IntegrityError:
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

    def validate_payload_shape(self, event_type: str, payload: Any) -> None:
        """Validate webhook payload shape before database writes (Issue #109)."""
        if not isinstance(payload, dict):
            raise ValueError("MALFORMED_PAYLOAD: Root webhook payload must be a JSON object.")

        if event_type == "pull_request":
            action = payload.get("action")
            if not action or not isinstance(action, str) or not action.strip():
                raise ValueError("MALFORMED_PAYLOAD: Missing or invalid 'action' field in pull_request webhook.")
            pr_data = payload.get("pull_request")
            if not isinstance(pr_data, dict):
                raise ValueError("MALFORMED_PAYLOAD: Missing or invalid 'pull_request' object in webhook payload.")
            if pr_data.get("id") is None and pr_data.get("number") is None:
                raise ValueError("MALFORMED_PAYLOAD: 'pull_request' object missing identifier ('id' or 'number').")
            repo_data = payload.get("repository")
            if not isinstance(repo_data, dict):
                raise ValueError("MALFORMED_PAYLOAD: Missing or invalid 'repository' object in webhook payload.")
            if not (repo_data.get("id") or repo_data.get("full_name") or repo_data.get("name")):
                raise ValueError("MALFORMED_PAYLOAD: 'repository' object missing identifier.")

        elif event_type == "installation":
            action = payload.get("action")
            if not action or not isinstance(action, str) or not action.strip():
                raise ValueError("MALFORMED_PAYLOAD: Missing or invalid 'action' field in installation webhook.")
            inst_data = payload.get("installation")
            if not isinstance(inst_data, dict) or not inst_data.get("id"):
                raise ValueError(
                    "MALFORMED_PAYLOAD: Missing or invalid 'installation' object with ID in webhook payload."
                )

        elif event_type == "ping":
            # Ping payload must be a valid JSON dictionary
            pass

    def extract_and_validate_timestamp(
        self,
        payload: Dict[str, Any],
        timestamp_header: Optional[str] = None,
        delivery_time_header: Optional[str] = None,
        date_header: Optional[str] = None,
        max_age_seconds: Optional[int] = None,
        max_future_skew_seconds: Optional[int] = None,
        require_timestamp: Optional[bool] = None,
    ) -> float:
        """Extract, parse, and validate webhook delivery timestamp for replay defense (Issue #109).

        Resolution hierarchy:
        1. X-Hub-Timestamp header
        2. X-GitHub-Delivery-Time header
        3. Date header
        4. Payload fields: timestamp, created_at, updated_at, head_commit.timestamp,
           pull_request.updated_at, pull_request.created_at, installation.updated_at,
           installation.created_at, hook.updated_at, hook.created_at, repository.updated_at.
        """
        max_age = max_age_seconds if max_age_seconds is not None else settings.WEBHOOK_MAX_AGE_SECONDS
        max_future_skew = (
            max_future_skew_seconds if max_future_skew_seconds is not None else settings.WEBHOOK_MAX_FUTURE_SKEW_SECONDS
        )
        should_require = require_timestamp if require_timestamp is not None else settings.WEBHOOK_REQUIRE_TIMESTAMP

        raw_val = (
            timestamp_header
            or delivery_time_header
            or date_header
            or payload.get("timestamp")
            or payload.get("created_at")
            or payload.get("updated_at")
            or (
                payload.get("head_commit", {}).get("timestamp")
                if isinstance(payload.get("head_commit"), dict)
                else None
            )
            or (
                payload.get("pull_request", {}).get("updated_at")
                if isinstance(payload.get("pull_request"), dict)
                else None
            )
            or (
                payload.get("pull_request", {}).get("created_at")
                if isinstance(payload.get("pull_request"), dict)
                else None
            )
            or (
                payload.get("installation", {}).get("updated_at")
                if isinstance(payload.get("installation"), dict)
                else None
            )
            or (
                payload.get("installation", {}).get("created_at")
                if isinstance(payload.get("installation"), dict)
                else None
            )
            or (payload.get("hook", {}).get("updated_at") if isinstance(payload.get("hook"), dict) else None)
            or (payload.get("hook", {}).get("created_at") if isinstance(payload.get("hook"), dict) else None)
            or (
                payload.get("repository", {}).get("updated_at") if isinstance(payload.get("repository"), dict) else None
            )
            or (
                payload.get("repository", {}).get("created_at") if isinstance(payload.get("repository"), dict) else None
            )
        )

        now_epoch = datetime.now(timezone.utc).timestamp()

        if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
            if should_require:
                raise ValueError("MISSING_TIMESTAMP: Webhook delivery timestamp is required for replay defense.")
            return now_epoch

        ts_epoch: Optional[float] = None
        try:
            if isinstance(raw_val, (int, float)):
                ts_epoch = float(raw_val)
                if ts_epoch > 1e11:  # Milliseconds
                    ts_epoch /= 1000.0
            elif isinstance(raw_val, str):
                cleaned = raw_val.strip()
                try:
                    numeric_val = float(cleaned)
                    if numeric_val > 1e11:
                        numeric_val /= 1000.0
                    ts_epoch = numeric_val
                except ValueError:
                    try:
                        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
                        ts_epoch = dt.timestamp()
                    except ValueError:
                        from email.utils import parsedate_to_datetime

                        dt = parsedate_to_datetime(cleaned)
                        ts_epoch = dt.timestamp()
        except Exception as e:
            logger.warning("Failed to parse webhook delivery timestamp '%s': %s", raw_val, e)
            raise ValueError(f"INVALID_TIMESTAMP: Webhook delivery timestamp '{raw_val}' could not be parsed.") from e

        if ts_epoch is None:
            raise ValueError(f"INVALID_TIMESTAMP: Webhook delivery timestamp '{raw_val}' could not be parsed.")

        age = now_epoch - ts_epoch
        if age > max_age:
            logger.warning(
                "Rejected stale webhook delivery: age %.1fs exceeds %ds TTL.",
                age,
                max_age,
            )
            raise ValueError(f"DELIVERY_STALE: Webhook delivery timestamp is older than {max_age} seconds.")

        future_skew = ts_epoch - now_epoch
        if future_skew > max_future_skew:
            logger.warning(
                "Rejected future webhook delivery: timestamp is %.1fs in the future, exceeding allowed clock skew of %ds.",
                future_skew,
                max_future_skew,
            )
            raise ValueError(
                f"DELIVERY_IN_FUTURE: Webhook delivery timestamp is {future_skew:.1f}s in the future, "
                f"exceeding allowed clock skew of {max_future_skew}s."
            )

        return ts_epoch

    async def process_webhook(
        self,
        event_type: str,
        payload_bytes: bytes,
        signature_header: Optional[str],
        delivery_id: str,
        timestamp_header: Optional[str] = None,
        delivery_time_header: Optional[str] = None,
        date_header: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Verify signature, enforce payload limits & replay defense, validate shape, and route event."""
        # 1. Verify HMAC-SHA256 signature
        if not signature_header:
            logger.warning("Rejected webhook: Missing HMAC signature header.")
            raise AuthenticationError("Invalid or missing GitHub webhook signature.")

        if not github_service.verify_webhook_signature(payload_bytes, signature_header):
            logger.warning("Rejected webhook: Invalid HMAC signature.")
            raise AuthenticationError("Invalid or missing GitHub webhook signature.")

        # 2. Check Idempotency via Delivery ID (atomic deduplication)
        if await self.is_duplicate_delivery(delivery_id):
            logger.info("Duplicate webhook delivery ignored: %s", delivery_id)
            return {
                "status": "ignored",
                "reason": "duplicate_delivery",
                "delivery_id": delivery_id,
            }

        # 3. Parse JSON payload and route event
        payload = None
        action = None
        try:
            try:
                payload = json.loads(payload_bytes.decode("utf-8"))
            except Exception as e:
                logger.error("Failed to parse webhook JSON for delivery %s: %s", delivery_id, e)
                raise ValueError(f"MALFORMED_JSON: Failed to decode JSON payload: {e}") from e

            # 4. Validate payload shape before database writes (Issue #109)
            self.validate_payload_shape(event_type, payload)

            # 5. Enforce Replay Defense: extract and validate timestamp before database writes
            self.extract_and_validate_timestamp(
                payload=payload,
                timestamp_header=timestamp_header,
                delivery_time_header=delivery_time_header,
                date_header=date_header,
            )

            action = payload.get("action")

            # 6. Record delivery as processing
            try:
                await self.record_delivery(delivery_id, event_type, action, payload, status="processing")
            except DuplicateDeliveryError:
                logger.info("Concurrent duplicate webhook delivery ignored: %s", delivery_id)
                return {"status": "ignored", "reason": "duplicate_delivery", "delivery_id": delivery_id}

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
            logger.error(
                "Error processing webhook %s (%s.%s): %s",
                delivery_id,
                event_type,
                action,
                e,
                exc_info=True,
            )
            # The failure may have left the transaction unusable (e.g. an IntegrityError mid-flush). Discard the
            # partial work first; otherwise recording "failed" raises too and the delivery stays "processing",
            # which is_duplicate_delivery treats as handled, so GitHub redeliveries would be ignored forever.
            await self.session.rollback()
            try:
                await self.update_delivery_status(delivery_id, "failed", error_message=str(e)[:2000])
            except Exception as status_err:
                logger.error(
                    "Could not mark webhook delivery %s as failed: %s", sanitize_log_value(delivery_id), status_err
                )
                await self.session.rollback()
            # Dispatch webhook.delivery_failed notification if organization is discoverable
            try:
                org_candidate = None
                if isinstance(payload, dict):
                    repo_dict = payload.get("repository", {})
                    owner_val = repo_dict.get("owner", {}).get("login") if isinstance(repo_dict, dict) else None
                    inst_val = payload.get("installation", {}).get("account", {}).get("login")
                    login_target = owner_val or inst_val
                    if login_target:
                        stmt_org = select(Organization).where(Organization.slug == str(login_target).lower())
                        res_org = await self.session.execute(stmt_org)
                        org_candidate = res_org.scalar_one_or_none()

                if org_candidate:
                    from app.services.notification_service import NotificationService

                    notif_svc = NotificationService(self.session)
                    await notif_svc.notify_organization_members(
                        organization_id=org_candidate.id,
                        event_type="webhook.delivery_failed",
                        category="webhook",
                        severity="high",
                        title="Webhook Processing Failed",
                        message=f"Webhook event '{event_type}.{action}' (delivery {delivery_id[:8]}) failed: {str(e)[:300]}",
                        source_module="webhook",
                        idempotency_key_prefix=f"webhook_failed_{delivery_id}",
                    )
            except Exception as notif_err:
                logger.warning("Failed to dispatch webhook failure notification: %s", notif_err)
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
            try:
                from app.services.notification_service import NotificationService

                notif_svc = NotificationService(self.session)
                await notif_svc.notify_organization_members(
                    organization_id=org.id,
                    event_type="repo.app_installed",
                    category="repository",
                    severity="info",
                    title="GitHub App Installed",
                    message=f"GitHub App installed for organization '{account_login}' ({synced_repos} repository/repositories synced).",
                    source_module="webhook",
                    idempotency_key_prefix=f"app_installed_{installation_id}",
                )
            except Exception as notif_err:
                logger.warning("Failed to dispatch app installed notification: %s", notif_err)

            return {"installation_id": installation_id, "account": account_login, "repositories_synced": synced_repos}

        elif action == "deleted":
            stmt = select(GitHubInstallation).where(GitHubInstallation.installation_id == installation_id)
            res = await self.session.execute(stmt)
            install = res.scalar_one_or_none()
            if install:
                install.is_active = False
                # Deactivate connected repositories
                await self.session.execute(
                    update(Repository).where(Repository.installation_id == install.id).values(is_active=False)
                )
                await self.session.commit()
                try:
                    if install.organization_id:
                        from app.services.notification_service import NotificationService

                        notif_svc = NotificationService(self.session)
                        await notif_svc.notify_organization_members(
                            organization_id=install.organization_id,
                            event_type="repo.app_uninstalled",
                            category="repository",
                            severity="warning",
                            title="GitHub App Uninstalled",
                            message=f"GitHub App uninstalled for organization '{install.account_login}'.",
                            source_module="webhook",
                            idempotency_key_prefix=f"app_uninstalled_{installation_id}",
                        )
                except Exception as notif_err:
                    logger.warning("Failed to dispatch app uninstalled notification: %s", notif_err)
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
                async with self.session.begin_nested():
                    self.session.add(repo)
            except IntegrityError:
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

            # 3. Idempotent Review and ReviewJob creation (one review per PR commit, one active job per review)
            from app.services.review_service import ReviewService

            _review, job, created_job = await ReviewService(self.session).ensure_review_and_job(
                pull_request_id=pr.id,
                repository_id=repo.id,
                commit_sha=head_sha,
                rerun_completed=False,
            )

            # Dispatch PR lifecycle notification
            try:
                if repo.organization_id:
                    from app.services.notification_service import NotificationService

                    notif_svc = NotificationService(self.session)
                    pr_evt = "pr.synchronized" if action == "synchronize" else "pr.opened"
                    action_display = (
                        "Updated with New Commits"
                        if action == "synchronize"
                        else ("Reopened" if action == "reopened" else "Opened")
                    )
                    await notif_svc.notify_organization_members(
                        organization_id=repo.organization_id,
                        event_type=pr_evt,
                        category="pull_request",
                        severity="low",
                        title=f"Pull Request #{pr_number} {action_display}",
                        message=f"PR #{pr_number}: '{title}' in {repo.full_name} ({action}) by {author_login}.",
                        repository_id=repo.id,
                        pull_request_id=pr.id,
                        source_module="webhook",
                        action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                        idempotency_key_prefix=f"pr_{action}_{pr.id}_{head_sha}",
                    )
            except Exception as notif_err:
                logger.warning("Failed to dispatch PR webhook notification: %s", notif_err)

            # 4. Hand the durable job to a worker. A job that stays queued (broker down, redelivered webhook)
            # is picked up by the sweeper, and claiming is atomic, so dispatching twice is harmless.
            if job is not None and job.status == "queued":
                from app.workers.dispatch import enqueue_review_job

                await enqueue_review_job(self.session, job.id, repo.id, pr.id)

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
