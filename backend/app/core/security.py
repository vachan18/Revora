"""Authentication, Password Hashing, JWT, and Security Utilities."""

import ipaddress
import socket
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import bcrypt
import jwt
from jwt.exceptions import PyJWTError as JWTError

from app.core.config import settings
from app.core.exceptions import AuthenticationError


class Role(str, Enum):
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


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
) -> str:
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "exp": expire,
        "iat": now,
    }
    if organization_id:
        to_encode["org_id"] = str(organization_id)

    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        return payload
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
    if not url:
        return url

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError(
            f"SSRF Protection: Unsupported scheme '{parsed.scheme}'. Only HTTP and HTTPS are permitted."
        )

    if parsed.username or parsed.password:
        raise ValueError("SSRF Protection: Embedded credentials in URLs are forbidden.")

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("SSRF Protection: URL must contain a valid hostname.")

    lower_host = hostname.lower()
    if lower_host in ("localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal") and not allow_loopback:
        raise ValueError(f"SSRF Protection: Access to restricted host '{hostname}' is blocked.")

    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise ValueError(f"SSRF Protection: Unable to resolve hostname '{hostname}'.") from e

    for item in addr_info:
        ip_str = item[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue

        if allow_loopback and ip.is_loopback:
            continue

        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise ValueError(
                f"SSRF Protection: Hostname '{hostname}' resolves to restricted IP address {ip_str}."
            )

        for net in FORBIDDEN_IP_NETWORKS:
            if ip in net:
                raise ValueError(
                    f"SSRF Protection: Hostname '{hostname}' resolves to forbidden network {net}."
                )

    return url
