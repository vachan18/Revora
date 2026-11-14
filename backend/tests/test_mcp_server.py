"""Unit & Integration Tests for Model Context Protocol (MCP) Server (Phase 7.6)."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.mcp.schemas import McpRequest
from app.mcp.server import McpServer
from app.models.mcp_audit_log import McpAuditLog


@pytest.mark.asyncio
async def test_mcp_tools_list(db_session: AsyncSession):
    server = McpServer(session=db_session)
    req = McpRequest(method="tools/list")
    resp = await server.handle_request(request=req, caller_id="test_caller", caller_scopes=["reviews:read"])

    assert resp.error is None
    assert "tools" in resp.result
    tool_names = {t["name"] for t in resp.result["tools"]}
    assert "review_diff" in tool_names
    assert "get_repository_context" in tool_names
    assert "generate_fix_proposal" in tool_names
    assert "generate_tests" in tool_names


@pytest.mark.asyncio
async def test_mcp_permission_denial_and_audit_logging(db_session: AsyncSession):
    server = McpServer(session=db_session)

    # Caller only has reviews:read, but calls fixes:propose
    req = McpRequest(
        method="tools/call",
        params={
            "name": "generate_fix_proposal",
            "arguments": {"file_path": "a.py", "line_start": 1, "issue_title": "t", "technical_evidence": "e"},
        },
    )
    resp = await server.handle_request(request=req, caller_id="unauthorized_caller", caller_scopes=["reviews:read"])

    assert resp.error is not None
    assert resp.error["code"] == -32001
    assert "Permission denied" in resp.error["message"]

    # Verify audit log was recorded with 'unauthorized' status
    stmt = select(McpAuditLog).where(McpAuditLog.caller_id == "unauthorized_caller")
    res = await db_session.execute(stmt)
    log = res.scalar_one_or_none()
    assert log is not None
    assert log.tool_name == "generate_fix_proposal"
    assert log.status == "unauthorized"


@pytest.mark.asyncio
async def test_mcp_authorized_tool_call_and_audit(db_session: AsyncSession):
    server = McpServer(session=db_session)

    req = McpRequest(
        method="tools/call",
        params={
            "name": "get_repository_context",
            "arguments": {"root_path": ".", "changed_files": ["app.py"]},
        },
    )
    resp = await server.handle_request(request=req, caller_id="authorized_caller", caller_scopes=["reviews:read"])

    assert resp.error is None
    assert "content" in resp.result
    assert len(resp.result["content"]) > 0

    # Verify audit log was recorded with 'success'
    stmt = select(McpAuditLog).where(McpAuditLog.caller_id == "authorized_caller")
    res = await db_session.execute(stmt)
    log = res.scalar_one_or_none()
    assert log is not None
    assert log.tool_name == "get_repository_context"
    assert log.status == "success"
    assert log.duration_ms >= 0
