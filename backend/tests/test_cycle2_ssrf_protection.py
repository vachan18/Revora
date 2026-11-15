"""Cycle 2: SSRF & Network Security Hardening Tests."""

import httpx
import pytest

from app.core.network import (
    SSRFSafeAsyncTransport,
    SSRFViolationError,
    validate_url,
)
from app.core.security import validate_url_ssrf_safe


def test_ssrf_unsafe_schemes_rejected():
    unsafe_schemes = [
        "file:///etc/passwd",
        "gopher://127.0.0.1:6379/_flushall",
        "ftp://ftp.internal.local/data.tar.gz",
        "ldap://ad.corp.net/ou=users",
        "dict://localhost:11211/stats",
    ]
    for url in unsafe_schemes:
        with pytest.raises(SSRFViolationError):
            validate_url(url)
        with pytest.raises(ValueError):
            validate_url_ssrf_safe(url)


def test_ssrf_embedded_credentials_rejected():
    with pytest.raises(SSRFViolationError):
        validate_url("https://admin:secret123@example.com/api")
    with pytest.raises(ValueError):
        validate_url_ssrf_safe("https://admin:secret123@example.com/api")


def test_ssrf_loopback_and_internal_ips_rejected():
    blocked_urls = [
        "http://127.0.0.1/admin",
        "http://localhost:8000/api",
        "http://[::1]/debug",
        "http://0.0.0.0:80",
        "http://10.0.0.1:8080/internal",
        "http://172.16.5.10/status",
        "http://192.168.1.254/router",
        "http://100.64.0.1/cgnat",
    ]
    for url in blocked_urls:
        with pytest.raises(SSRFViolationError):
            validate_url(url)


def test_ssrf_cloud_metadata_endpoints_blocked():
    cloud_metadata_targets = [
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://100.100.100.200/latest/meta-data/",
        "http://instance-data/latest/meta-data/",
    ]
    for url in cloud_metadata_targets:
        with pytest.raises(SSRFViolationError):
            validate_url(url)


def test_ssrf_public_fqdn_permitted():
    valid_urls = [
        "https://api.github.com",
        "https://google.com",
        "https://cloudflare.com",
    ]
    for url in valid_urls:
        validated = validate_url(url)
        assert validated == url


@pytest.mark.asyncio
async def test_ssrf_safe_transport_intercepts_private_connection():
    """Ensure SSRFSafeAsyncTransport blocks private outbound connections at connection time."""
    transport = SSRFSafeAsyncTransport()
    req = httpx.Request("GET", "http://127.0.0.1:8080/secret")

    with pytest.raises(SSRFViolationError) as exc_info:
        await transport.handle_async_request(req)

    assert "SSRF" in exc_info.value.code or "Internal" in exc_info.value.message


@pytest.mark.asyncio
async def test_ssrf_safe_transport_intercepts_cloud_metadata():
    transport = SSRFSafeAsyncTransport()
    req = httpx.Request("GET", "http://169.254.169.254/latest/meta-data/iam/security-credentials/")

    with pytest.raises(SSRFViolationError):
        await transport.handle_async_request(req)
