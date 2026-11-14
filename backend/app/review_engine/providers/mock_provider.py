"""Deterministic Mock AI Provider for Offline CI & Testing."""

import json
import re
from typing import Any, Dict, List, Optional

from app.review_engine.providers.base import BaseAIProvider


class MockAIProvider(BaseAIProvider):
    def __init__(
        self,
        model_name: str = "mock-v1",
        canned_response: Optional[str] = None,
    ):
        super().__init__(model_name=model_name, api_key="mock-key")
        self.canned_response = canned_response
        self.call_history: List[Dict[str, Any]] = []

    @property
    def provider_name(self) -> str:
        return "mock"

    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        self.call_history.append({
            "prompt": prompt,
            "system_prompt": system_prompt,
            "json_mode": json_mode,
            "temperature": temperature,
        })

        if self.canned_response is not None:
            return self.canned_response

        # Analyze prompt contents to simulate intelligent structured LLM responses
        findings = []

        # Check for simulated bugs
        if "division by zero" in prompt.lower() or "/ 0" in prompt:
            findings.append({
                "category": "bug",
                "severity": "high",
                "file_path": self._extract_first_file(prompt),
                "line_start": self._extract_first_line(prompt, default=10),
                "line_end": self._extract_first_line(prompt, default=10),
                "title": "Unchecked Zero Division",
                "description": "Division operation does not validate denominator against zero.",
                "technical_evidence": "Denominators are passed directly without null/zero check.",
                "potential_impact": "Will raise ZeroDivisionError and crash worker process.",
                "suggested_remediation": "Validate that denominator != 0 before performing division.",
                "confidence_score": 0.95,
                "validation_status": "validated",
                "remediation_snippet": "if denominator == 0:\n    raise ValueError('Denominator cannot be zero')"
            })

        # Check for simulated security issues
        if "exec(" in prompt or "eval(" in prompt:
            findings.append({
                "category": "security",
                "severity": "critical",
                "file_path": self._extract_first_file(prompt),
                "line_start": self._extract_first_line(prompt, default=15),
                "line_end": self._extract_first_line(prompt, default=15),
                "title": "Remote Code Execution via Eval",
                "description": "Dynamic code execution using eval/exec on untrusted parameters.",
                "technical_evidence": "eval(...) called on user-supplied argument.",
                "potential_impact": "Full server takeover and arbitrary remote command execution.",
                "suggested_remediation": "Replace dynamic eval with safe AST literal parser.",
                "confidence_score": 0.99,
                "validation_status": "validated",
                "remediation_snippet": "import ast\nresult = ast.literal_eval(payload)"
            })

        if "select * from" in prompt.lower() and "%s" not in prompt and "?" not in prompt:
            findings.append({
                "category": "security",
                "severity": "critical",
                "file_path": self._extract_first_file(prompt),
                "line_start": self._extract_first_line(prompt, default=20),
                "line_end": self._extract_first_line(prompt, default=20),
                "title": "SQL Injection Flaw",
                "description": "User input is formatted or concatenated directly into SQL statement.",
                "technical_evidence": "SQL query string formatted with variables.",
                "potential_impact": "Unauthorized database read/write and authentication bypass.",
                "suggested_remediation": "Use parameterized queries or ORM query builder.",
                "confidence_score": 0.98,
                "validation_status": "validated",
                "remediation_snippet": "cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))"
            })

        # Check for simulated performance issues
        if "n+1" in prompt.lower() or "for item in" in prompt.lower() and "query" in prompt.lower():
            findings.append({
                "category": "performance",
                "severity": "medium",
                "file_path": self._extract_first_file(prompt),
                "line_start": self._extract_first_line(prompt, default=25),
                "line_end": self._extract_first_line(prompt, default=26),
                "title": "Potential N+1 Database Query in Loop",
                "description": "Database query executed sequentially inside an iteration loop.",
                "technical_evidence": "Query operation invoked inside for loop.",
                "potential_impact": "Degraded latency and excessive database connection pool exhaustion.",
                "suggested_remediation": "Batch query using IN clause or ORM joinedload / prefetch_related.",
                "confidence_score": 0.90,
                "validation_status": "validated",
                "remediation_snippet": "records = db.query(Item).filter(Item.id.in_(item_ids)).all()"
            })

        if not json_mode:
            return f"Review completed with {len(findings)} findings found."

        return json.dumps({"findings": findings})

    def _extract_first_file(self, prompt: str) -> str:
        match = re.search(r"File:\s*([^\s\n\r]+)", prompt)
        if match:
            return match.group(1).strip()
        match = re.search(r"diff --git a/([^\s]+) b/([^\s]+)", prompt)
        if match:
            return match.group(2).strip()
        return "src/app.py"

    def _extract_first_line(self, prompt: str, default: int = 1) -> int:
        match = re.search(r"\+(\d+)(?:,(\d+))?", prompt)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                pass
        return default

    async def check_health(self) -> bool:
        return True
