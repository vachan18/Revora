"""REVORA Model Context Protocol (MCP) Server (Phase 7.6)."""

import time
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.mcp.schemas import REVORA_MCP_TOOLS, McpRequest, McpResponse, McpToolDefinition
from app.models.mcp_audit_log import McpAuditLog
from app.models.review_finding import ReviewFinding
from app.review_engine.fix_suggestions.fix_generator import FixProposalGenerator
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.repo_intelligence.analyzer import RepoIntelligenceAnalyzer
from app.review_engine.schemas import EngineFinding, ReviewCategory, Severity
from app.review_engine.telemetry import OP_MCP, ai_call_scope, persist_ai_calls
from app.review_engine.test_generator.generator import TestSuiteGenerator


class McpServer:
    """Model Context Protocol (MCP) Server with Authentication, Scoped Permissions, and Audit Logging."""

    VALID_SCOPES = {"reviews:read", "reviews:write", "fixes:propose", "tests:generate", "admin"}

    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session
        self.tools: Dict[str, McpToolDefinition] = {t.name: t for t in REVORA_MCP_TOOLS}

    async def handle_request(
        self,
        request: McpRequest,
        caller_id: str,
        caller_scopes: List[str],
    ) -> McpResponse:
        """Route and execute an incoming MCP JSON-RPC 2.0 request."""
        req_id = request.id or "1"

        if request.method == "tools/list":
            return McpResponse(
                id=req_id,
                result={
                    "tools": [
                        {
                            "name": t.name,
                            "description": t.description,
                            "inputSchema": t.inputSchema,
                        }
                        for t in REVORA_MCP_TOOLS
                    ]
                },
            )

        elif request.method == "tools/call":
            params = request.params or {}
            tool_name = params.get("name")
            tool_args = params.get("arguments", {})

            if not tool_name or tool_name not in self.tools:
                return McpResponse(
                    id=req_id,
                    error={"code": -32601, "message": f"Method or tool '{tool_name}' not found."},
                )

            tool_def = self.tools[tool_name]
            required_scope = tool_def.required_scope

            # Permission Check
            has_permission = "admin" in caller_scopes or required_scope in caller_scopes
            if not has_permission:
                await self._log_audit(
                    caller_id=caller_id,
                    tool_name=tool_name,
                    scope=required_scope,
                    args=tool_args,
                    status="unauthorized",
                    duration_ms=0,
                    error=f"Caller missing required scope: {required_scope}",
                )
                return McpResponse(
                    id=req_id,
                    error={"code": -32001, "message": f"Permission denied. Required scope: '{required_scope}'."},
                )

            # Tool Execution with Duration & Audit Logging
            start_time = time.perf_counter()
            ai_calls = None
            try:
                try:
                    async with ai_call_scope(OP_MCP) as ai_calls:
                        result_payload = await self._execute_tool(tool_name, tool_args)
                finally:
                    # Recorded before the audit-log commit; tool execution leaves no other pending writes.
                    if self.session is not None:
                        await persist_ai_calls(self.session, ai_calls)
                duration_ms = int((time.perf_counter() - start_time) * 1000)

                await self._log_audit(
                    caller_id=caller_id,
                    tool_name=tool_name,
                    scope=required_scope,
                    args=tool_args,
                    status="success",
                    duration_ms=duration_ms,
                )

                return McpResponse(
                    id=req_id,
                    result={"content": [{"type": "text", "text": str(result_payload)}]},
                )
            except Exception as e:
                duration_ms = int((time.perf_counter() - start_time) * 1000)
                logger.error(f"Error executing MCP tool {tool_name}: {e}")

                await self._log_audit(
                    caller_id=caller_id,
                    tool_name=tool_name,
                    scope=required_scope,
                    args=tool_args,
                    status="error",
                    duration_ms=duration_ms,
                    error=str(e),
                )

                return McpResponse(
                    id=req_id,
                    error={"code": -32000, "message": f"Tool execution failed: {str(e)}"},
                )

        else:
            return McpResponse(
                id=req_id,
                error={"code": -32601, "message": f"Unsupported MCP method: '{request.method}'"},
            )

    async def _execute_tool(self, name: str, args: Dict[str, Any]) -> Any:
        """Dispatch tool implementation."""
        if name == "review_diff":
            diff = args.get("diff_text", "")
            sha = args.get("commit_sha", "HEAD")
            pipeline = ReviewPipeline()
            result = await pipeline.run(diff_text=diff, commit_sha=sha)
            return {
                "conclusion": result.summary.conclusion,
                "total_findings": result.summary.total_findings,
                "critical_count": result.summary.critical_count,
                "summary": result.summary.summary_markdown,
            }

        elif name == "get_repository_context":
            root = args.get("root_path", ".")
            changed = args.get("changed_files", [])
            intel = RepoIntelligenceAnalyzer.analyze_repository(root_path=root, changed_files=changed)
            return {
                "languages": intel.primary_languages,
                "frameworks": [f.name for f in intel.detected_frameworks],
                "conventions": [c.tool for c in intel.conventions],
                "bounded_context": intel.to_prompt_context(max_chars=2000),
            }

        elif name == "generate_fix_proposal":
            f_path = args.get("file_path", "")
            l_start = args.get("line_start", 1)
            title = args.get("issue_title", "")
            evidence = args.get("technical_evidence", "")
            hint = args.get("remediation_hint", "")

            generator = FixProposalGenerator()
            finding = EngineFinding(
                category=ReviewCategory.SECURITY,
                severity=Severity.HIGH,
                file_path=f_path,
                line_start=l_start,
                line_end=l_start,
                title=title,
                description=title,
                technical_evidence=evidence,
                potential_impact="Potential flaw",
                suggested_remediation=hint,
            )
            return await generator.generate_fix(finding)

        elif name == "generate_tests":
            from app.review_engine.schemas import DiffHunk, ParsedFileDiff
            code = args.get("code_snippet", "")
            fpath = args.get("file_path", "test.py")
            framework = args.get("framework", "pytest")

            hunk = DiffHunk(old_start=1, old_lines=1, new_start=1, new_lines=1, header="@@ -1,1 +1,1 @@", content=code)
            pfd = ParsedFileDiff(file_path=fpath, status="modified", hunks=[hunk], additions=1, deletions=0, all_changed_lines=[1])
            generator = TestSuiteGenerator()
            return await generator.generate_tests_for_diff([pfd], framework=framework)

        elif name == "get_security_findings":
            repo_id = args.get("repository_id", "")
            if not self.session:
                return {"findings": []}
            stmt = select(ReviewFinding).where(
                ReviewFinding.repository_id == repo_id,
                ReviewFinding.category == "security",
            )
            res = await self.session.execute(stmt)
            findings = res.scalars().all()
            return {
                "count": len(findings),
                "findings": [
                    {
                        "id": f.id,
                        "file_path": f.file_path,
                        "line": f.line_start,
                        "severity": f.severity,
                        "title": f.title,
                        "cwe_id": f.cwe_id,
                    }
                    for f in findings
                ],
            }

    async def _log_audit(
        self,
        caller_id: str,
        tool_name: str,
        scope: str,
        args: Dict[str, Any],
        status: str,
        duration_ms: int,
        error: Optional[str] = None,
    ):
        """Record audit log entry for tool execution."""
        if not self.session:
            return
        try:
            summary = str(list(args.keys()))
            log_entry = McpAuditLog(
                caller_id=caller_id,
                tool_name=tool_name,
                permission_scope=scope,
                arguments_summary=summary,
                status=status,
                error_message=error,
                duration_ms=duration_ms,
            )
            self.session.add(log_entry)
            await self.session.commit()
        except Exception as e:
            logger.warning(f"Failed to record MCP audit log: {e}")
