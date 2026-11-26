"""FastAPI REST/HTTP Endpoint for Model Context Protocol (MCP) (Phase 7.6)."""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_rate_limit
from app.core.database import get_db
from app.core.exceptions import AuthenticationError
from app.core.security import Role, decode_access_token
from app.mcp.schemas import McpRequest, McpResponse
from app.mcp.server import McpServer

router = APIRouter(prefix="/mcp", tags=["Model Context Protocol (MCP)"], dependencies=[Depends(check_rate_limit)])

# MCP scopes granted per REVORA role. Writes and AI-spending tools follow the same role ladder as the REST API.
ROLE_MCP_SCOPES: Dict[str, List[str]] = {
    Role.VIEWER.value: ["reviews:read"],
    Role.MEMBER.value: ["reviews:read", "fixes:propose", "tests:generate"],
    Role.ADMIN.value: ["reviews:read", "reviews:write", "fixes:propose", "tests:generate"],
}


@router.post("", response_model=McpResponse, status_code=status.HTTP_200_OK)
async def handle_mcp_message(
    request: McpRequest,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """
    Model Context Protocol (MCP) JSON-RPC 2.0 Endpoint.

    Callers authenticate with a REVORA access token, sent as ``Authorization: Bearer <token>`` or ``X-API-Key``.
    Scopes come from the caller's role and every tool runs inside the caller's organization.
    """
    token: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif x_api_key:
        token = x_api_key.strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API Key or Authorization Bearer token for MCP access.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = decode_access_token(token)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired MCP credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_id = claims.get("sub")
    organization_id = claims.get("org_id")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed MCP credentials.")
    if not organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MCP access requires membership in an organization.",
        )

    server = McpServer(session=db)
    return await server.handle_request(
        request=request,
        caller_id=f"user:{user_id}",
        caller_scopes=ROLE_MCP_SCOPES.get(str(claims.get("role", "")), []),
        organization_id=str(organization_id),
    )
