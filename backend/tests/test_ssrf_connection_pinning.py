"""Connection-time SSRF enforcement: IP pinning, DNS rebinding, pagination and provider wiring."""

import asyncio
import socket
from typing import List

import httpx
import pytest

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.network import (
    SSRFSafeAsyncTransport,
    SSRFSafeNetworkBackend,
    SSRFViolationError,
    get_ssrf_safe_client,
    validate_url,
)
from app.integrations.github import _next_page_url


def _addrinfo(*ips: str):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in ips]


def _install_resolver(monkeypatch, answers: List[List[str]]):
    """Patch DNS so successive lookups return successive answers (simulates a rebinding resolver)."""
    calls = {"n": 0}

    def fake_sync(host, port, *args, **kwargs):
        idx = min(calls["n"], len(answers) - 1)
        calls["n"] += 1
        return _addrinfo(*answers[idx])

    async def fake_async(host, port, *args, **kwargs):
        return fake_sync(host, port)

    monkeypatch.setattr(socket, "getaddrinfo", fake_sync)
    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", fake_async)
    return calls


class _RecordingBackend:
    """Inner backend stub: records the address dialled instead of opening a socket."""

    def __init__(self):
        self.dialled: List[str] = []

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        self.dialled.append(host)
        raise ConnectionAbortedError("stub backend: no real socket")

    async def sleep(self, seconds):  # pragma: no cover - not exercised
        await asyncio.sleep(seconds)


@pytest.mark.asyncio
async def test_backend_dials_validated_ip_not_hostname(monkeypatch):
    _install_resolver(monkeypatch, [["93.184.216.34"]])
    inner = _RecordingBackend()
    backend = SSRFSafeNetworkBackend(inner=inner)

    with pytest.raises(ConnectionAbortedError):
        await backend.connect_tcp("api.example.com", 443)

    assert inner.dialled == ["93.184.216.34"]


@pytest.mark.asyncio
async def test_backend_falls_back_to_next_validated_ip(monkeypatch):
    _install_resolver(monkeypatch, [["2606:2800:220:1:248:1893:25c8:1946", "93.184.216.34"]])
    sentinel = object()

    class _FirstFails(_RecordingBackend):
        async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
            self.dialled.append(host)
            if len(self.dialled) == 1:
                raise OSError("network unreachable")
            return sentinel

    inner = _FirstFails()
    stream = await SSRFSafeNetworkBackend(inner=inner).connect_tcp("dual.example.com", 443)

    assert stream is sentinel
    assert inner.dialled == ["2606:2800:220:1:248:1893:25c8:1946", "93.184.216.34"]


@pytest.mark.asyncio
async def test_dns_rebinding_between_check_and_connect_is_blocked(monkeypatch):
    """First lookup (the pre-check) is public; the connect-time lookup rebinds to cloud metadata."""
    calls = _install_resolver(monkeypatch, [["93.184.216.34"], ["169.254.169.254"]])

    assert validate_url("https://rebind.example/") == "https://rebind.example/"

    async with get_ssrf_safe_client() as client:
        with pytest.raises(SSRFViolationError):
            await client.get("https://rebind.example/latest/meta-data/")

    assert calls["n"] == 2


@pytest.mark.asyncio
async def test_client_rejects_hostname_resolving_to_private_ip(monkeypatch):
    _install_resolver(monkeypatch, [["10.0.0.5"]])
    async with get_ssrf_safe_client() as client:
        with pytest.raises(SSRFViolationError):
            await client.get("https://internal.example/")


@pytest.mark.asyncio
async def test_any_restricted_answer_rejects_destination(monkeypatch):
    _install_resolver(monkeypatch, [["93.184.216.34", "127.0.0.1"]])
    async with get_ssrf_safe_client() as client:
        with pytest.raises(SSRFViolationError):
            await client.get("https://mixed.example/")


@pytest.mark.asyncio
async def test_resolution_failure_maps_to_httpx_connect_error(monkeypatch):
    async def failing(*args, **kwargs):
        raise socket.gaierror("Name or service not known")

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", failing)
    async with get_ssrf_safe_client() as client:
        with pytest.raises(httpx.ConnectError):
            await client.get("https://does-not-exist.example/")


@pytest.mark.asyncio
async def test_transport_installs_ssrf_backend_in_pool():
    transport = SSRFSafeAsyncTransport()
    assert isinstance(transport._pool._network_backend, SSRFSafeNetworkBackend)
    await transport.aclose()


def test_allow_loopback_never_unlocks_metadata_hostnames():
    with pytest.raises(SSRFViolationError):
        validate_url("http://metadata.google.internal/computeMetadata/v1/", allow_loopback=True, resolve=False)
    with pytest.raises(SSRFViolationError):
        validate_url("http://169.254.169.254/", allow_loopback=True, resolve=False)
    assert validate_url("http://localhost:11434/api/tags", allow_loopback=True, resolve=False)


@pytest.mark.asyncio
async def test_unix_socket_connections_rejected():
    with pytest.raises(SSRFViolationError):
        await SSRFSafeNetworkBackend().connect_unix_socket("/var/run/docker.sock")


@pytest.mark.asyncio
async def test_pinned_connection_preserves_host_header_end_to_end():
    """Real socket round trip: connect is pinned to the IP, but the server still sees the hostname."""
    seen = {}

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        raw = await reader.readuntil(b"\r\n\r\n")
        for line in raw.decode().split("\r\n"):
            if line.lower().startswith("host:"):
                seen["host"] = line.split(":", 1)[1].strip()
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        async with get_ssrf_safe_client(allow_loopback=True, timeout=5.0) as client:
            resp = await client.get(f"http://localhost:{port}/health")
        assert resp.status_code == 200
        assert resp.text == "ok"
        assert seen["host"] == f"localhost:{port}"

        async with get_ssrf_safe_client(timeout=5.0) as client:
            with pytest.raises(SSRFViolationError):
                await client.get(f"http://localhost:{port}/health")
    finally:
        server.close()
        await server.wait_closed()


def _paged_response(link: str) -> httpx.Response:
    return httpx.Response(200, json=[], headers={"Link": link})


def test_github_pagination_follows_github_api_links():
    resp = _paged_response('<https://api.github.com/repositories/1/pulls?page=2>; rel="next"')
    assert _next_page_url(resp) == "https://api.github.com/repositories/1/pulls?page=2"
    assert _next_page_url(httpx.Response(200, json=[])) is None


@pytest.mark.parametrize(
    "link",
    [
        '<https://attacker.example/steal>; rel="next"',
        '<http://api.github.com/repositories/1/pulls?page=2>; rel="next"',
        '<https://api.github.com.attacker.example/x>; rel="next"',
        '<https://api.github.com:8443/x>; rel="next"',
    ],
)
def test_github_pagination_refuses_foreign_links(link):
    with pytest.raises(RevoraException):
        _next_page_url(_paged_response(link))


@pytest.mark.asyncio
async def test_ollama_loopback_blocked_in_hosted_environment(monkeypatch):
    from app.review_engine.providers.ollama_provider import OllamaProvider

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    provider = OllamaProvider(model_name="llama3", base_url="http://localhost:11434")
    with pytest.raises(SSRFViolationError):
        await provider.complete("hello")
