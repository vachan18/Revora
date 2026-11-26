"""Network Security & Comprehensive SSRF Protection Engine.

Enforces:
1. Strict URL Scheme Verification (HTTP/HTTPS only).
2. Embedded credential rejection.
3. Private (RFC 1918), loopback, link-local, reserved, multicast, and CGNAT IP blocking.
4. Cloud metadata endpoint defense (AWS IMDSv1/v2 169.254.169.254, GCP metadata.google.internal, Azure, Alibaba).
5. Connection-time resolution, validation and IP pinning (defeating DNS rebinding attacks).
6. Per-hop redirect destination validation (defeating redirect-based SSRF bypasses).
"""

import asyncio
import ipaddress
import socket
from typing import Any, Iterable, List, Optional, Set, cast
from urllib.parse import urlparse

import httpcore
import httpx

from app.core.exceptions import RevoraException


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

# Restricted hostnames that ``allow_loopback`` may unlock. Metadata hostnames are never unlocked.
LOOPBACK_HOSTNAMES: Set[str] = {"localhost", "127.0.0.1", "::1"}

# Upper bound on DNS resolution inside the connection path when httpx supplies no connect timeout.
DEFAULT_RESOLVE_TIMEOUT_SECONDS = 10.0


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


def _check_hostname(hostname: str, allow_loopback: bool) -> Optional[str]:
    """Reject empty/restricted hostnames. Returns the validated IP when ``hostname`` is an IP literal."""
    if not hostname:
        raise SSRFViolationError("Destination hostname cannot be empty.")

    lower_host = hostname.lower().strip("[]")
    if lower_host in RESTRICTED_HOSTNAMES and not (allow_loopback and lower_host in LOOPBACK_HOSTNAMES):
        raise SSRFViolationError(f"Access to restricted hostname '{hostname}' is blocked.")

    try:
        direct_ip = ipaddress.ip_address(lower_host)
    except ValueError:
        return None  # Not an IP literal: DNS resolution is required

    if not is_ip_safe(direct_ip, allow_loopback=allow_loopback):
        raise SSRFViolationError(
            f"Destination IP '{direct_ip}' belongs to a private, loopback, or cloud-metadata network."
        )
    return str(direct_ip)


def _validate_resolved_ips(hostname: str, ip_strings: Iterable[str], allow_loopback: bool) -> List[str]:
    """Validate every resolved IP; a single restricted answer rejects the whole destination."""
    validated_ips: List[str] = []
    for ip_str in ip_strings:
        try:
            ip_obj = ipaddress.ip_address(ip_str.split("%", 1)[0])
        except ValueError:
            continue
        if not is_ip_safe(ip_obj, allow_loopback=allow_loopback):
            raise SSRFViolationError(f"Hostname '{hostname}' resolves to restricted IP address '{ip_str}'.")
        if ip_str not in validated_ips:
            validated_ips.append(ip_str)

    if not validated_ips:
        raise SSRFViolationError(f"No valid IP addresses resolved for hostname '{hostname}'.")
    return validated_ips


def validate_destination_address(hostname: str, allow_loopback: bool = False) -> List[str]:
    """Resolve destination hostname and verify every resolved IP against restricted network boundaries.

    Returns the list of validated IP strings. Raises SSRFViolationError if any IP is restricted.
    """
    direct_ip = _check_hostname(hostname, allow_loopback)
    if direct_ip is not None:
        return [direct_ip]

    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise SSRFViolationError(f"Unable to resolve destination hostname '{hostname}': {e}") from e

    return _validate_resolved_ips(hostname, (str(item[4][0]) for item in addr_info), allow_loopback)


async def resolve_destination_address(
    hostname: str,
    port: int,
    allow_loopback: bool = False,
    resolve_timeout: Optional[float] = None,
) -> List[str]:
    """Asynchronously resolve ``hostname`` once and return its validated IPs.

    Used at socket-connect time so the address that was validated is the address that is dialled.
    Resolution failures surface as ``httpcore.ConnectError`` (mapped to ``httpx.ConnectError``) so
    callers keep their normal network-error handling; policy violations raise ``SSRFViolationError``.
    """
    direct_ip = _check_hostname(hostname, allow_loopback)
    if direct_ip is not None:
        return [direct_ip]

    loop = asyncio.get_running_loop()
    try:
        addr_info = await asyncio.wait_for(
            loop.getaddrinfo(hostname, port, type=socket.SOCK_STREAM),
            timeout=resolve_timeout or DEFAULT_RESOLVE_TIMEOUT_SECONDS,
        )
    except (asyncio.TimeoutError, OSError) as exc:  # socket.gaierror is an OSError
        raise httpcore.ConnectError(f"Unable to resolve destination hostname '{hostname}'") from exc

    return _validate_resolved_ips(hostname, (str(item[4][0]) for item in addr_info), allow_loopback)


def validate_url(url: str, allow_loopback: bool = False, resolve: bool = True) -> str:
    """Validate URL scheme, structure, credentials, and destination IP safety.

    With ``resolve=False`` only the static checks run (scheme, credentials, restricted hostnames,
    IP literals); DNS answers are then validated at connection time by ``SSRFSafeNetworkBackend``.
    """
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

    if resolve:
        validate_destination_address(hostname, allow_loopback=allow_loopback)
    else:
        _check_hostname(hostname, allow_loopback)
    return url


class SSRFSafeNetworkBackend(httpcore.AsyncNetworkBackend):
    """httpcore network backend that resolves, validates and pins the destination IP at connect time.

    httpcore hands us the hostname; we resolve it exactly once, reject the connection if any answer is
    restricted, and dial a validated IP. TLS still uses the original hostname for SNI and certificate
    verification (httpcore passes it to ``start_tls``) and the Host header is unchanged, so a DNS
    rebinding answer between "check" and "connect" can no longer redirect the socket.
    """

    def __init__(self, allow_loopback: bool = False, inner: Optional[httpcore.AsyncNetworkBackend] = None):
        self.allow_loopback = allow_loopback
        # httpcore declares a stub AnyIOBackend when anyio is absent; anyio is an httpx dependency.
        self._inner: httpcore.AsyncNetworkBackend = (
            inner if inner is not None else cast(httpcore.AsyncNetworkBackend, httpcore.AnyIOBackend())
        )

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: Optional[float] = None,  # noqa: ASYNC109 - httpcore interface
        local_address: Optional[str] = None,
        socket_options: Optional[Iterable[Any]] = None,
    ) -> httpcore.AsyncNetworkStream:
        ips = await resolve_destination_address(host, port, allow_loopback=self.allow_loopback, resolve_timeout=timeout)
        # Every candidate was validated above; try them in resolver order (e.g. IPv6 then IPv4) so
        # dual-stack hosts with one unreachable family still connect, as plain httpx would.
        last_error: Optional[Exception] = None
        for ip in ips:
            try:
                return await self._inner.connect_tcp(
                    ip, port, timeout=timeout, local_address=local_address, socket_options=socket_options
                )
            except (httpcore.ConnectError, httpcore.ConnectTimeout, OSError) as exc:
                last_error = exc
        raise last_error or httpcore.ConnectError(f"No reachable address for '{host}'")

    async def connect_unix_socket(
        self,
        path: str,
        timeout: Optional[float] = None,  # noqa: ASYNC109 - httpcore interface
        socket_options: Optional[Iterable[Any]] = None,
    ) -> httpcore.AsyncNetworkStream:
        raise SSRFViolationError("Unix socket connections are forbidden for outbound requests.")

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


class SSRFSafeAsyncTransport(httpx.AsyncHTTPTransport):
    """AsyncHTTPTransport that validates every request URL and pins each connection to a validated IP.

    Redirect hops are separate ``handle_async_request`` calls, so each hop is validated the same way.
    """

    def __init__(self, allow_loopback: bool = False, **kwargs: Any):
        super().__init__(**kwargs)
        self.allow_loopback = allow_loopback
        # httpx exposes no public hook for the network backend; fail loudly if the internals move
        # rather than silently running without connection-time enforcement.
        if not hasattr(self._pool, "_network_backend"):
            raise RuntimeError("Unsupported httpcore version: cannot install SSRF-safe network backend.")
        self._pool._network_backend = SSRFSafeNetworkBackend(allow_loopback=allow_loopback)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        validate_url(str(request.url), allow_loopback=self.allow_loopback, resolve=False)
        return await super().handle_async_request(request)


def get_ssrf_safe_client(
    allow_loopback: bool = False,
    timeout: float = 30.0,
    follow_redirects: bool = False,
    **kwargs: Any,
) -> httpx.AsyncClient:
    """Create an httpx.AsyncClient whose connections are SSRF-validated and IP-pinned.

    Redirects are off by default (matching httpx) so credential-bearing calls never chase a redirect
    unless the caller opts in; when enabled, every hop is re-validated by the transport.
    """
    transport = SSRFSafeAsyncTransport(allow_loopback=allow_loopback)
    return httpx.AsyncClient(
        transport=transport,
        timeout=timeout,
        follow_redirects=follow_redirects,
        **kwargs,
    )
