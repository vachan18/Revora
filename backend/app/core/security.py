"""Authentication, Password Hashing, JWT, Cryptography, and Security Utilities."""

import base64
import hashlib
import ipaddress
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, Optional
from uuid import uuid4

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Response
from jwt.exceptions import PyJWTError as JWTError

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.token_manager import token_manager


class Role(str, Enum):
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


def derive_fernet_key(raw_key: str) -> bytes:
    """Derive a URL-safe base64-encoded 32-byte Fernet key."""
    if not raw_key:
        raise ValueError("Encryption key cannot be empty.")
    try:
        raw_bytes = raw_key.encode("utf-8")
        decoded = base64.urlsafe_b64decode(raw_bytes)
        if len(decoded) == 32:
            return raw_bytes
    except Exception:  # noqa: S110
        pass
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_secret(value: Optional[str], key: Optional[str] = None) -> Optional[str]:
    """Encrypt a secret string using Fernet AES encryption."""
    if value is None:
        return None
    if value == "":
        return ""
    fernet = Fernet(derive_fernet_key(key or settings.ENCRYPTION_KEY))
    return fernet.encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: Optional[str], key: Optional[str] = None) -> Optional[str]:
    """Decrypt a Fernet AES-encrypted ciphertext back to plain text."""
    if value is None:
        return None
    if value == "":
        return ""
    fernet = Fernet(derive_fernet_key(key or settings.ENCRYPTION_KEY))
    try:
        return fernet.decrypt(value.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        if not value.startswith("gAAAAA"):
            return value
        raise ValueError("Failed to decrypt secret: invalid encryption key or corrupted data.") from None


# In-memory revocation cache with expiration timestamps: {jti: exp_timestamp}
_REVOKED_TOKENS: Dict[str, float] = {}


def verify_password(plain_password: str, hashed_password: str) -> bool:
    pw_bytes = plain_password.encode("utf-8")[:72]
    hashed_bytes = hashed_password.encode("utf-8")
    try:
        return bcrypt.checkpw(pw_bytes, hashed_bytes)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    pw_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def create_access_token(
    subject: str,
    role: str = Role.MEMBER,
    organization_id: Optional[str] = None,
    expires_delta: Optional[timedelta] = None,
    email: Optional[str] = None,
    family_id: Optional[str] = None,
) -> str:
    now = datetime.now(timezone.utc)
    if expires_delta:  # noqa: SIM108
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "exp": expire,
        "iat": now,
        "jti": str(uuid4()),
        "token_type": "access",
    }
    if email:
        to_encode["email"] = email
    if organization_id:
        to_encode["org_id"] = str(organization_id)
    if family_id:
        to_encode["family_id"] = str(family_id)

    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(
    subject: str,
    role: str = Role.MEMBER,
    organization_id: Optional[str] = None,
    email: Optional[str] = None,
    family_id: Optional[str] = None,
    jti: Optional[str] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES)
    token_family = str(family_id or uuid4())
    token_jti = str(jti or uuid4())

    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "exp": expire,
        "iat": now,
        "jti": token_jti,
        "family_id": token_family,
        "token_type": "refresh",
    }
    if email:
        to_encode["email"] = email
    if organization_id:
        to_encode["org_id"] = str(organization_id)

    # Register active refresh token in distributed token manager
    token_manager.register_family(token_family, token_jti)

    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def revoke_token(token: str) -> None:
    """Revoke a token by its JTI and family lineage."""
    token_manager.revoke_token_string(token)


def is_token_revoked(payload: Dict[str, Any]) -> bool:
    """Check if token's JTI or family is in the revocation registry."""
    return token_manager.is_token_revoked(payload)


def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: Optional[str] = None,
) -> None:
    """Attach secure HttpOnly SameSite cookies for browser credential management."""
    access_max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    response.set_cookie(
        key="revora_access_token",
        value=access_token,
        max_age=access_max_age,
        expires=access_max_age,
        path="/",
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        domain=settings.COOKIE_DOMAIN,
    )
    if refresh_token:
        refresh_max_age = settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60
        response.set_cookie(
            key="revora_refresh_token",
            value=refresh_token,
            max_age=refresh_max_age,
            expires=refresh_max_age,
            path="/",
            httponly=True,
            samesite=settings.COOKIE_SAMESITE,
            secure=settings.COOKIE_SECURE,
            domain=settings.COOKIE_DOMAIN,
        )


def clear_auth_cookies(response: Response) -> None:
    """Remove browser session cookies on logout."""
    response.delete_cookie(
        key="revora_access_token",
        path="/",
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        domain=settings.COOKIE_DOMAIN,
    )
    response.delete_cookie(
        key="revora_refresh_token",
        path="/",
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        domain=settings.COOKIE_DOMAIN,
    )


def decode_access_token(token: str) -> Dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        # Refresh tokens are long-lived and carry the same identity claims; they must never authorize API calls.
        if payload.get("token_type") != "access":
            raise AuthenticationError("Invalid token type. Expected access token.")
        if is_token_revoked(payload):
            raise AuthenticationError("Token has been revoked.")
        return payload
    except AuthenticationError:
        raise
    except JWTError as e:
        raise AuthenticationError("Could not validate credentials") from e


def decode_refresh_token(token: str) -> Dict[str, Any]:
    """Decode and validate a refresh token's signature and expiration."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        if payload.get("token_type") != "refresh":
            raise AuthenticationError("Invalid token type. Expected refresh token.")
        return payload
    except AuthenticationError:
        raise
    except jwt.ExpiredSignatureError as e:
        raise AuthenticationError("Refresh token has expired.") from e
    except JWTError as e:
        raise AuthenticationError("Could not validate credentials") from e


def mask_secret(secret: Optional[str]) -> str:
    """Mask sensitive tokens or API keys, showing only prefix and suffix."""
    if not secret:
        return ""
    if len(secret) <= 8:
        return "********"
    return f"{secret[:4]}...{secret[-4:]}"


FORBIDDEN_IP_NETWORKS = [
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("192.88.99.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("255.255.255.255/32"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


def validate_url_ssrf_safe(url: str, allow_loopback: bool = False) -> str:
    """Validate that a URL is safe against Server-Side Request Forgery (SSRF).

    Rejects non-HTTP(S) schemes, embedded credentials, private/loopback/link-local/cloud-metadata IPs,
    and hostnames that resolve to restricted internal networks.
    """
    from app.core.network import SSRFViolationError, validate_url

    try:
        return validate_url(url, allow_loopback=allow_loopback)
    except SSRFViolationError as err:
        raise ValueError(f"SSRF Protection: {err.message}") from err
