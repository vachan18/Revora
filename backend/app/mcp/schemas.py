"""Model Context Protocol (MCP) Schemas and Tool Definitions (Phase 7.6)."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class McpToolParameter(BaseModel):
    type: str
    description: str
    enum: Optional[List[str]] = None


class McpToolDefinition(BaseModel):
    name: str
    description: str
    required_scope: str  # reviews:read, reviews:write, fixes:propose, tests:generate
    inputSchema: Dict[str, Any]


class McpRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: Optional[str] = "1"
    method: str  # tools/list or tools/call
    params: Optional[Dict[str, Any]] = Field(default_factory=dict)

    model_config = ConfigDict(extra="forbid")


class McpResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: Optional[str] = "1"
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None


# Controlled List of Exposed MCP Tools
REVORA_MCP_TOOLS: List[McpToolDefinition] = [
    McpToolDefinition(
        name="review_diff",
        description="Run REVORA review pipeline against a unified git diff.",
        required_scope="reviews:read",
        inputSchema={
            "type": "object",
            "properties": {
                "diff_text": {"type": "string", "description": "Unified git diff string"},
                "commit_sha": {"type": "string", "description": "Commit SHA or HEAD"},
            },
            "required": ["diff_text"],
        },
    ),
    McpToolDefinition(
        name="get_repository_context",
        description="Retrieve bounded architecture, languages, frameworks, and symbols for a repository.",
        required_scope="reviews:read",
        inputSchema={
            "type": "object",
            "properties": {
                "changed_files": {"type": "array", "items": {"type": "string"}, "description": "List of modified files"},
                "file_contents": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                    "description": "Manifest and changed-file contents keyed by repository-relative path",
                },
            },
            "required": [],
        },
    ),
    McpToolDefinition(
        name="generate_fix_proposal",
        description="Generate an AI-assisted patch proposal with side effects analysis for a code finding.",
        required_scope="fixes:propose",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Target file path"},
                "line_start": {"type": "integer", "description": "Line number where issue begins"},
                "issue_title": {"type": "string", "description": "Title or rule of finding"},
                "technical_evidence": {"type": "string", "description": "Vulnerable code snippet"},
                "remediation_hint": {"type": "string", "description": "Suggested fix direction"},
            },
            "required": ["file_path", "line_start", "issue_title", "technical_evidence"],
        },
    ),
    McpToolDefinition(
        name="generate_tests",
        description="Generate unit or regression test cases covering edge and security conditions.",
        required_scope="tests:generate",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path of modified file"},
                "code_snippet": {"type": "string", "description": "Code to test"},
                "framework": {"type": "string", "enum": ["pytest", "vitest", "jest"], "description": "Test framework"},
            },
            "required": ["file_path", "code_snippet"],
        },
    ),
    McpToolDefinition(
        name="get_security_findings",
        description="Query verified security findings and vulnerabilities with CWE and OWASP mappings.",
        required_scope="reviews:read",
        inputSchema={
            "type": "object",
            "properties": {
                "repository_id": {"type": "string", "description": "Repository identifier"},
                "min_severity": {"type": "string", "enum": ["critical", "high", "medium", "low", "info"]},
            },
            "required": ["repository_id"],
        },
    ),
]
