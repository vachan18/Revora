"""GitHub App Integration Service."""

import hashlib
import hmac
import os
import time
from typing import Any, Dict, List, Optional, Tuple
import httpx
from jose import jwt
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
        if settings.GITHUB_APP_PRIVATE_KEY:
            return settings.GITHUB_APP_PRIVATE_KEY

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

    @staticmethod
    def verify_webhook_signature(payload_bytes: bytes, signature_header: Optional[str]) -> bool:
        """Verify GitHub HMAC-SHA256 signature."""
        if not settings.GITHUB_WEBHOOK_SECRET or not signature_header:
            return False

        if not signature_header.startswith("sha256="):
            return False

        expected_sig = signature_header.split("sha256=")[1]
        mac = hmac.new(
            settings.GITHUB_WEBHOOK_SECRET.encode("utf-8"),
            msg=payload_bytes,
            digestmod=hashlib.sha256,
        )
        return hmac.compare_digest(mac.hexdigest(), expected_sig)


github_service = GitHubService()
