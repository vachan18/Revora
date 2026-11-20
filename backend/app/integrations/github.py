"""GitHub App Integration Service."""

import hashlib
import hmac
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx
import jwt

from app.core.config import settings
from app.core.exceptions import AuthenticationError, RevoraException
from app.core.logging import logger

GITHUB_API_BASE = "https://api.github.com"


class GitHubService:
    def __init__(self):
        self.app_id = settings.GITHUB_APP_ID
        self.webhook_secret = settings.GITHUB_WEBHOOK_SECRET
        self._private_key = self._load_private_key()
        # In-memory cache for installation tokens: {installation_id: (token, expires_at_timestamp)}
        self._token_cache: Dict[int, Tuple[str, float]] = {}

    def _load_private_key(self) -> Optional[str]:
        if settings.effective_github_private_key:
            return settings.effective_github_private_key

        if settings.GITHUB_APP_PRIVATE_KEY_PATH and os.path.exists(settings.GITHUB_APP_PRIVATE_KEY_PATH):
            try:
                with open(settings.GITHUB_APP_PRIVATE_KEY_PATH, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as e:
                logger.error(f"Failed to read GitHub App private key from path: {e}")
        return None

    def get_app_jwt(self) -> str:
        """Generate a short-lived RS256 JWT for authenticating as the GitHub App."""
        if not self.app_id or not self._private_key:
            raise AuthenticationError("GitHub App credentials (APP_ID and PRIVATE_KEY) are not configured.")

        now = int(time.time())
        payload = {
            "iat": now - 60,  # 60s in the past to compensate for clock drift
            "exp": now + (10 * 60),  # Max 10 minutes
            "iss": str(self.app_id),
        }
        return jwt.encode(payload, self._private_key, algorithm="RS256")

    async def get_installation_access_token(self, installation_id: int) -> str:
        """Retrieve or reuse a cached GitHub installation access token."""
        now = time.time()
        # Check cache (valid for at least 300 more seconds)
        if installation_id in self._token_cache:
            token, expires_at = self._token_cache[installation_id]
            if expires_at - now > 300:
                return token

        app_jwt = self.get_app_jwt()
        headers = {
            "Authorization": f"Bearer {app_jwt}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "revora-app",
        }
        url = f"{GITHUB_API_BASE}/app/installations/{installation_id}/access_tokens"

        async with httpx.AsyncClient() as client:
            resp = await client.post(url, headers=headers)
            if resp.status_code != 201:
                logger.error(f"Failed to create installation token for {installation_id}: {resp.status_code} {resp.text}")
                raise RevoraException(
                    message=f"Failed to obtain GitHub installation access token: {resp.text}",
                    status_code=resp.status_code,
                )
            data = resp.json()
            token = data["token"]
            # Typically valid for 1 hour; cache for 50 minutes (3000s)
            self._token_cache[installation_id] = (token, now + 3000)
            return token

    async def _get_auth_headers(self, installation_id: int, custom_accept: Optional[str] = None) -> Dict[str, str]:
        token = await self.get_installation_access_token(installation_id)
        return {
            "Authorization": f"token {token}",
            "Accept": custom_accept or "application/vnd.github.v3+json",
            "User-Agent": "revora-app",
        }

    async def get_installation_repositories(self, installation_id: int) -> List[Dict[str, Any]]:
        """List all repositories accessible to the installation."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/installation/repositories"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(f"Failed to list installation repositories: {resp.text}", status_code=resp.status_code)
            return resp.json().get("repositories", [])

    async def get_repository_metadata(self, installation_id: int, owner: str, repo: str) -> Dict[str, Any]:
        """Fetch repository details from GitHub."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(f"Failed to fetch repo {owner}/{repo}: {resp.text}", status_code=resp.status_code)
            return resp.json()

    async def get_pull_requests(self, installation_id: int, owner: str, repo: str, state: str = "open") -> List[Dict[str, Any]]:
        """List pull requests for a repository."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls?state={state}&per_page=100"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(f"Failed to fetch pull requests for {owner}/{repo}: {resp.text}", status_code=resp.status_code)
            return resp.json()

    async def get_pull_request(self, installation_id: int, owner: str, repo: str, pr_number: int) -> Dict[str, Any]:
        """Fetch metadata for a specific pull request."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{pr_number}"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(f"Failed to fetch PR #{pr_number}: {resp.text}", status_code=resp.status_code)
            return resp.json()

    async def get_pull_request_files(self, installation_id: int, owner: str, repo: str, pr_number: int) -> List[Dict[str, Any]]:
        """Fetch changed files for a pull request."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{pr_number}/files?per_page=100"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(f"Failed to fetch files for PR #{pr_number}: {resp.text}", status_code=resp.status_code)
            return resp.json()

    async def get_pull_request_diff(self, installation_id: int, owner: str, repo: str, pr_number: int) -> str:
        """Fetch unified diff for a pull request."""
        headers = await self._get_auth_headers(installation_id, custom_accept="application/vnd.github.v3.diff")
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{pr_number}"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(f"Failed to fetch diff for PR #{pr_number}: {resp.text}", status_code=resp.status_code)
            return resp.text

    async def get_commit_metadata(self, installation_id: int, owner: str, repo: str, commit_sha: str) -> Dict[str, Any]:
        """Fetch commit details."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/commits/{commit_sha}"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(f"Failed to fetch commit {commit_sha}: {resp.text}", status_code=resp.status_code)
            return resp.json()

    async def create_pull_request_review(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        pr_number: int,
        commit_sha: str,
        body: str,
        comments: Optional[List[Dict[str, Any]]] = None,
        event: str = "COMMENT",
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        """Publish a pull request review (summary + inline comments) with rate limit handling and retries.
        
        Uses GitHub Pull Requests Review API:
        POST /repos/{owner}/{repo}/pulls/{pull_number}/reviews
        """
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{pr_number}/reviews"

        payload: Dict[str, Any] = {
            "commit_id": commit_sha,
            "body": body,
            "event": event,
        }
        if comments:
            payload["comments"] = comments

        delay = 1.0
        last_error = None

        for attempt in range(1, max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.post(url, headers=headers, json=payload)

                    # Handle GitHub Rate Limit
                    if resp.status_code in (403, 429) and "rate limit" in resp.text.lower():
                        retry_after = resp.headers.get("retry-after")
                        reset_time = resp.headers.get("x-ratelimit-reset")
                        wait_seconds = float(retry_after) if retry_after else (
                            max(1.0, float(reset_time) - time.time()) if reset_time else delay * 2
                        )
                        logger.warning(
                            f"GitHub rate limit encountered (attempt {attempt}/{max_retries}). "
                            f"Backing off for {wait_seconds:.1f}s."
                        )
                        if attempt < max_retries:
                            import asyncio
                            await asyncio.sleep(min(wait_seconds, 10.0))
                            delay *= 2
                            continue
                        raise RevoraException(f"GitHub rate limit exceeded: {resp.text}", status_code=429)

                    # 422 Unprocessable Entity: e.g. line outside diff or invalid position
                    if resp.status_code == 422 and comments:
                        logger.warning(
                            f"GitHub rejected inline comments with 422: {resp.text}. "
                            f"Falling back to summary-only review."
                        )
                        # Retry with summary only + appended findings in body
                        payload["comments"] = []
                        resp = await client.post(url, headers=headers, json=payload)

                    if resp.status_code not in (200, 201):
                        logger.error(f"GitHub review creation failed ({resp.status_code}): {resp.text}")
                        raise RevoraException(
                            f"Failed to publish review to PR #{pr_number}: {resp.text}",
                            status_code=resp.status_code,
                        )

                    return resp.json()
            except (httpx.TimeoutException, httpx.NetworkError) as err:
                last_error = err
                logger.warning(f"Network error communicating with GitHub API (attempt {attempt}/{max_retries}): {err}")
                if attempt < max_retries:
                    import asyncio
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                raise RevoraException(f"GitHub API unreachable after {max_retries} attempts: {last_error}") from err

        raise RevoraException(f"Failed to publish review after {max_retries} attempts: {last_error}")

    async def get_pull_request_comments(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        pr_number: int,
    ) -> List[Dict[str, Any]]:
        """Fetch all existing inline review comments on a pull request to avoid duplicate postings."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{pr_number}/comments?per_page=100"

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                logger.warning(f"Could not fetch PR comments for #{pr_number}: {resp.text}")
                return []
            return resp.json()

    async def get_pull_request_reviews(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        pr_number: int,
    ) -> List[Dict[str, Any]]:
        """Fetch submitted reviews on a pull request (used to detect an already-published REVORA review)."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{pr_number}/reviews?per_page=100"

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RevoraException(
                    f"Could not fetch reviews for PR #{pr_number}: HTTP {resp.status_code}",
                    status_code=502,
                )
            return resp.json()

    async def post_pull_request_comment(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        pr_number: int,
        commit_id: str,
        body: str,
        path: str,
        line: int,
        side: str = "RIGHT",
    ) -> Dict[str, Any]:
        """Post a single inline review comment on a pull request diff."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{pr_number}/comments"

        payload = {
            "body": body,
            "commit_id": commit_id,
            "path": path,
            "line": line,
            "side": side,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code not in (200, 201):
                raise RevoraException(
                    f"Failed to post inline comment to {path}:{line}: {resp.text}",
                    status_code=resp.status_code,
                )
            return resp.json()

    async def create_check_run(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        name: str,
        head_sha: str,
        status: str = "in_progress",
        conclusion: Optional[str] = None,
        output: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a GitHub Check Run (POST /repos/{owner}/{repo}/check-runs)."""
        headers = await self._get_auth_headers(installation_id, custom_accept="application/vnd.github+json")
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/check-runs"
        payload: Dict[str, Any] = {
            "name": name,
            "head_sha": head_sha,
            "status": status,
        }
        if conclusion:
            payload["conclusion"] = conclusion
        if output:
            payload["output"] = output

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code not in (200, 201):
                logger.warning(f"Failed to create check run {name} on {owner}/{repo}: {resp.status_code} {resp.text}")
                return {}
            return resp.json()

    async def update_check_run(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        check_run_id: int,
        status: str = "completed",
        conclusion: Optional[str] = "success",
        output: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Update a GitHub Check Run (PATCH /repos/{owner}/{repo}/check-runs/{check_run_id})."""
        headers = await self._get_auth_headers(installation_id, custom_accept="application/vnd.github+json")
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/check-runs/{check_run_id}"
        payload: Dict[str, Any] = {
            "status": status,
            "conclusion": conclusion,
        }
        if output:
            payload["output"] = output

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.patch(url, headers=headers, json=payload)
            if resp.status_code not in (200, 201):
                logger.warning(f"Failed to update check run {check_run_id} on {owner}/{repo}: {resp.status_code} {resp.text}")
                return {}
            return resp.json()

    async def create_commit_status(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        commit_sha: str,
        state: str,
        target_url: Optional[str] = None,
        description: Optional[str] = None,
        context: str = "revora/security-review",
    ) -> Dict[str, Any]:
        """Post a commit status check (POST /repos/{owner}/{repo}/statuses/{sha})."""
        headers = await self._get_auth_headers(installation_id)
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/statuses/{commit_sha}"
        payload: Dict[str, Any] = {
            "state": state,
            "context": context,
            "description": (description or "")[:140],
        }
        if target_url:
            payload["target_url"] = target_url

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code not in (200, 201):
                logger.warning(f"Failed to post commit status on {commit_sha}: {resp.status_code} {resp.text}")
                return {}
            return resp.json()

    @staticmethod
    def verify_webhook_signature(payload_bytes: bytes, signature_header: Optional[str]) -> bool:
        """Verify GitHub HMAC-SHA256 signature using constant-time comparison."""
        if not settings.GITHUB_WEBHOOK_SECRET or not signature_header:
            return False

        if not signature_header.startswith("sha256="):
            return False

        parts = signature_header.split("sha256=")
        if len(parts) < 2 or not parts[1].strip():
            return False

        expected_sig = parts[1].strip()
        mac = hmac.new(
            settings.GITHUB_WEBHOOK_SECRET.encode("utf-8"),
            msg=payload_bytes,
            digestmod=hashlib.sha256,
        )
        return hmac.compare_digest(mac.hexdigest(), expected_sig)


github_service = GitHubService()
