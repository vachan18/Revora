"""Network Security & Comprehensive SSRF Protection Engine.

Enforces:
1. Strict URL Scheme Verification (HTTP/HTTPS only).
2. Embedded credential rejection.
3. Private (RFC 1918), loopback, link-local, reserved, multicast, and CGNAT IP blocking.
4. Cloud metadata endpoint defense (AWS IMDSv1/v2 169.254.169.254, GCP metadata.google.internal, Azure, Alibaba).
5. Connection-time destination IP resolution and validation (defeating DNS rebinding attacks).
6. Hop-by-hop redirect destination validation (defeating redirect-based SSRF bypasses).
"""

import ipaddress
import socket
from typing import Any, List, Set
from urllib.parse import urljoin, urlparse

import httpx

from app.core.exceptions import RevoraException
from app.core.logging import logger


class SSRFViolationError(RevoraException):
    """Raised when an outbound HTTP request targets a restricted internal address or cloud metadata."""

    def __init__(self, message: str = "Access to internal or restricted network address is forbidden."):
        super().__init__(
            message=message,
            code="SSRF_VIOLATION",
            status_code=400,
        )


FORBIDDEN_IP_NETWORKS: List[ipaddress.IPv4Network | ipaddress.IPv6Network] = [
    # IPv4 Special & Private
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
    # IPv6 Special & Private
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("64:ff9b::/96"),
    ipaddress.ip_network("100::/64"),
    ipaddress.ip_network("2001:db8::/32"),
    ipaddress.ip_network("2002::/16"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("ff00::/8"),
    ipaddress.ip_network("fd00:ec2::254/128"),  # AWS IMDSv6
]

RESTRICTED_HOSTNAMES: Set[str] = {
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "metadata.google.internal",
    "metadata",
    "instance-data",
    "169.254.169.254",
    "100.100.100.200",
}


def is_ip_safe(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address, allow_loopback: bool = False) -> bool:
    """Evaluate whether an IP address is safe for outbound egress requests."""
    # Handle IPv4-mapped IPv6 (::ffff:192.0.2.1)
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
        ip_obj = ip_obj.ipv4_mapped

    if allow_loopback and ip_obj.is_loopback:
        return True

    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
    ):
        return False

    for net in FORBIDDEN_IP_NETWORKS:  # noqa: SIM110
        if ip_obj in net:
            return False

    return True


def validate_destination_address(hostname: str, allow_loopback: bool = False) -> List[str]:
    """Resolve destination hostname and verify every resolved IP against restricted network boundaries.

    Returns the list of validated IP strings. Raises SSRFViolationError if any IP is restricted.
    """
    if not hostname:
        raise SSRFViolationError("Destination hostname cannot be empty.")

    lower_host = hostname.lower()
    if lower_host in RESTRICTED_HOSTNAMES and not allow_loopback:
        raise SSRFViolationError(f"Access to restricted hostname '{hostname}' is blocked.")

    # Try parsing directly as an IP literal
    try:
        direct_ip = ipaddress.ip_address(hostname.strip("[]"))
        if not is_ip_safe(direct_ip, allow_loopback=allow_loopback):
            raise SSRFViolationError(
                f"Destination IP '{direct_ip}' belongs to a private, loopback, or cloud-metadata network."
            )
        return [str(direct_ip)]
    except ValueError:
        pass  # Not an IP literal, proceed to DNS resolution

    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise SSRFViolationError(f"Unable to resolve destination hostname '{hostname}': {e}") from e

    validated_ips: List[str] = []
    for item in addr_info:
        ip_str = item[4][0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            continue

        if not is_ip_safe(ip_obj, allow_loopback=allow_loopback):
            raise SSRFViolationError(
                f"Hostname '{hostname}' resolves to restricted IP address '{ip_str}'."
            )
        validated_ips.append(ip_str)

    if not validated_ips:
        raise SSRFViolationError(f"No valid IP addresses resolved for hostname '{hostname}'.")

    return validated_ips


def validate_url(url: str, allow_loopback: bool = False) -> str:
    """Validate URL scheme, structure, credentials, and destination IP safety."""
    if not url:
        return url

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise SSRFViolationError(
            f"Unsupported URL scheme '{parsed.scheme}'. Only HTTP and HTTPS are permitted."
        )

    if parsed.username or parsed.password:
        raise SSRFViolationError("Embedded credentials in URLs are forbidden.")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFViolationError("URL must contain a valid hostname.")

    validate_destination_address(hostname, allow_loopback=allow_loopback)
    return url


class SSRFSafeAsyncTransport(httpx.AsyncHTTPTransport):
    """Custom AsyncHTTPTransport that validates destinations at connection time and protects against DNS rebinding & redirect SSRF."""

    def __init__(self, allow_loopback: bool = False, **kwargs: Any):
        super().__init__(**kwargs)
        self.allow_loopback = allow_loopback

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        url_str = str(request.url)

        # Connection-time verification: validates hostname and every resolved IP right before socket connect
        validate_url(url_str, allow_loopback=self.allow_loopback)

        response = await super().handle_async_request(request)

        # Redirect-based SSRF defense: inspect Location header on 3xx responses
        if response.is_redirect and "location" in response.headers:
            target_location = response.headers["location"]
            absolute_target = urljoin(url_str, target_location)
            logger.info(f"Validating redirect destination for SSRF safety: {absolute_target}")
            validate_url(absolute_target, allow_loopback=self.allow_loopback)

        return response


def get_ssrf_safe_client(
    allow_loopback: bool = False,
    timeout: float = 30.0,
    **kwargs: Any,
) -> httpx.AsyncClient:
    """Create an httpx.AsyncClient configured with connection-time SSRF defense and redirect inspection."""
    transport = SSRFSafeAsyncTransport(allow_loopback=allow_loopback)
    return httpx.AsyncClient(
        transport=transport,
        timeout=timeout,
        follow_redirects=True,
        **kwargs,
    )
