"""Deterministic Mock AI Provider for Offline CI & Testing."""

import json
import re
from typing import Any, Dict, List, Optional

from app.review_engine.providers.base import BaseAIProvider, ProviderCompletion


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

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> ProviderCompletion:
        """Deterministic usage (~4 chars per token) so telemetry can be tested offline.

        Delegates to ``complete`` so test subclasses that override it keep working.
        """
        text = await self.complete(
            prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            temperature=temperature,
        )
        return ProviderCompletion(
            text=text,
            input_tokens=(len(prompt) + len(system_prompt)) // 4,
            output_tokens=len(text) // 4,
            finish_reason="stop",
        )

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

        # ── 1. Bugs ──
        if "division by zero" in prompt.lower() or "/ denominator" in prompt or "denominator == 0" in prompt:
            line_num = self._extract_line_for_pattern(prompt, "/ denominator", default=12)
            findings.append({
                "category": "bug",
                "severity": "high",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Unchecked Zero Division",
                "description": "Division operation does not validate denominator against zero.",
                "technical_evidence": "Denominators are passed directly without null/zero check.",
                "potential_impact": "Will raise ZeroDivisionError and crash worker process.",
                "suggested_remediation": "Validate that denominator != 0 before performing division.",
                "confidence_score": 0.95,
                "validation_status": "validated",
                "remediation_snippet": "if denominator == 0:\n    raise ValueError('Denominator cannot be zero')",
            })

        if "items[len(items)]" in prompt or "off-by-one" in prompt.lower() or ("len(" in prompt and "[len(" in prompt):
            line_num = self._extract_line_for_pattern(prompt, "items[len(items)]", default=5)
            findings.append({
                "category": "bug",
                "severity": "medium",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Off-by-One Array Indexing",
                "description": "Array indexed with length rather than length - 1 causing IndexError.",
                "technical_evidence": "items[len(items)] accesses index equal to length.",
                "potential_impact": "IndexError raised at runtime when accessing list.",
                "suggested_remediation": "Access items[len(items) - 1] or items[-1].",
                "confidence_score": 0.95,
                "validation_status": "validated",
                "remediation_snippet": "return items[-1]",
            })

        if "open(file_path" in prompt or "read_log_unclosed" in prompt:
            line_num = self._extract_line_for_pattern(prompt, "open(file_path", default=10)
            findings.append({
                "category": "bug",
                "severity": "medium",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Unclosed File Resource Leak",
                "description": "File handle is opened without using a context manager or explicit close block.",
                "technical_evidence": "f = open(...) called directly without with statement.",
                "potential_impact": "File descriptor leak leading to resource exhaustion under load.",
                "suggested_remediation": "Use with open(...) as f: context manager.",
                "confidence_score": 0.94,
                "validation_status": "validated",
                "remediation_snippet": "with open(file_path, 'r') as f:\n    return f.read()",
            })

        # ── 2. Security ──
        if "os.system" in prompt or "run_backup" in prompt:
            line_num = self._extract_line_for_pattern(prompt, "os.system", default=3)
            findings.append({
                "category": "security",
                "severity": "critical",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Command Injection via os.system",
                "description": "Unsanitized user variable passed directly into shell command.",
                "technical_evidence": "os.system(f'tar -czf backup.tar.gz {folder_name}') executes raw shell.",
                "potential_impact": "Arbitrary command execution on host operating system.",
                "suggested_remediation": "Use subprocess.run with argument list and shell=False.",
                "confidence_score": 0.99,
                "validation_status": "validated",
                "remediation_snippet": "import subprocess\nsubprocess.run(['tar', '-czf', 'backup.tar.gz', folder_name], check=True)",
            })

        if "exec(" in prompt or "eval(" in prompt:
            line_num = self._extract_line_for_pattern(prompt, "eval(", default=5)
            findings.append({
                "category": "security",
                "severity": "critical",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Remote Code Execution via Eval",
                "description": "Dynamic code execution using eval/exec on untrusted parameters.",
                "technical_evidence": "eval(...) called on user-supplied argument.",
                "potential_impact": "Full server takeover and arbitrary remote command execution.",
                "suggested_remediation": "Replace dynamic eval with safe AST literal parser.",
                "confidence_score": 0.99,
                "validation_status": "validated",
                "remediation_snippet": "import ast\nresult = ast.literal_eval(payload)",
            })

        if "select * from" in prompt.lower() and "%s" not in prompt and "?" not in prompt:
            line_num = self._extract_line_for_pattern(prompt, "select * from", default=20)
            findings.append({
                "category": "security",
                "severity": "critical",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "SQL Injection Flaw",
                "description": "User input is formatted or concatenated directly into SQL statement.",
                "technical_evidence": "SQL query string formatted with variables.",
                "potential_impact": "Unauthorized database read/write and authentication bypass.",
                "suggested_remediation": "Use parameterized queries or ORM query builder.",
                "confidence_score": 0.98,
                "validation_status": "validated",
                "remediation_snippet": "cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))",
            })

        if "httpx" in prompt.lower() and "client.get(url)" in prompt.lower():
            line_num = self._extract_line_for_pattern(prompt, "client.get(url)", default=13)
            findings.append({
                "category": "security",
                "severity": "high",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Server-Side Request Forgery",
                "description": "An externally supplied URL is requested without destination validation.",
                "technical_evidence": "httpx client requests the caller-provided url directly.",
                "potential_impact": "Internal network services or cloud metadata endpoints may be accessed.",
                "suggested_remediation": "Validate URL scheme and resolved destination against an SSRF deny policy.",
                "confidence_score": 0.97,
                "validation_status": "validated",
                "remediation_snippet": "validated_url = validate_url_ssrf_safe(url)\nreturn await client.get(validated_url)",
            })

        # ── 3. Performance ──
        if (
            "n+1" in prompt.lower()
            or ("for user in" in prompt.lower() and ("select(order)" in prompt.lower() or "db.execute" in prompt.lower()))
            or ("for item in" in prompt.lower() and "query" in prompt.lower())
        ):
            line_num = self._extract_line_for_pattern(prompt, "db.execute", default=32)
            findings.append({
                "category": "performance",
                "severity": "medium",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Potential N+1 Database Query in Loop",
                "description": "Database query executed sequentially inside an iteration loop.",
                "technical_evidence": "Query operation invoked inside for loop.",
                "potential_impact": "Degraded latency and excessive database connection pool exhaustion.",
                "suggested_remediation": "Batch query using IN clause or ORM joinedload / prefetch_related.",
                "confidence_score": 0.90,
                "validation_status": "validated",
                "remediation_snippet": "records = db.query(Item).filter(Item.id.in_(item_ids)).all()",
            })

        if (
            "+= str(r)" in prompt.lower()
            or "+= line" in prompt
            or "output_text +=" in prompt
            or "string concatenation" in prompt.lower()
        ):
            line_num = self._extract_line_for_pattern(prompt, "+= str(r)", default=17)
            findings.append({
                "category": "performance",
                "severity": "medium",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Quadratic String Concatenation in Loop",
                "description": "Repeated string concatenation inside loop allocates O(N^2) memory buffers.",
                "technical_evidence": "String concatenation in loop.",
                "potential_impact": "Severe memory churn and latency regression on large payloads.",
                "suggested_remediation": "Collect strings in a list and use ''.join(chunks).",
                "confidence_score": 0.92,
                "validation_status": "validated",
                "remediation_snippet": "return ''.join(chunks)",
            })

        if "raw_data = f.read()" in prompt or "parse_bulk_export" in prompt:
            line_num = self._extract_line_for_pattern(prompt, "raw_data = f.read()", default=13)
            findings.append({
                "category": "performance",
                "severity": "low",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Unbounded In-Memory File Buffering",
                "description": "Entire file content loaded into memory at once with f.read().",
                "technical_evidence": "Unbounded read() on export file can cause Out-Of-Memory killed worker.",
                "potential_impact": "Process termination when parsing multi-gigabyte files.",
                "suggested_remediation": "Stream processing or chunked iterative json parsing.",
                "confidence_score": 0.91,
                "validation_status": "validated",
                "remediation_snippet": "for chunk in iter(lambda: f.read(65536), b''):\n    process(chunk)",
            })

        # ── 4. Code Quality ──
        if "except exception:" in prompt.lower() and "pass" in prompt.lower():
            line_num = self._extract_line_for_pattern(prompt, "except exception", default=42)
            findings.append({
                "category": "code_quality",
                "severity": "low",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Swallowed Exception with Bare Pass",
                "description": "Catching general Exception and swallowing with pass hides bugs.",
                "technical_evidence": "try ... except Exception: pass pattern found.",
                "potential_impact": "Silent failures make debugging production errors impossible.",
                "suggested_remediation": "Log exception or catch specific subclasses.",
                "confidence_score": 0.89,
                "validation_status": "validated",
                "remediation_snippet": "except SpecificError as e:\n    logger.error('Failed', exc_info=e)",
            })

        if "options={}" in prompt or "register_handler" in prompt:
            line_num = self._extract_line_for_pattern(prompt, "options={}", default=7)
            findings.append({
                "category": "code_quality",
                "severity": "low",
                "file_path": self._extract_first_file(prompt),
                "line_start": line_num,
                "line_end": line_num,
                "title": "Mutable Default Argument in Function Signature",
                "description": "Dictionary default parameter persists across all function invocations.",
                "technical_evidence": "options={} passed as default argument.",
                "potential_impact": "Cross-request state mutation bugs.",
                "suggested_remediation": "Use options=None and initialize options = {} inside function.",
                "confidence_score": 0.95,
                "validation_status": "validated",
                "remediation_snippet": "def register_handler(name, options=None):\n    if options is None:\n        options = {}",
            })

        if not json_mode:
            return f"Review completed with {len(findings)} findings found."

        return json.dumps({"findings": findings})

    def _extract_line_for_pattern(self, prompt: str, pattern: str, default: int = 1) -> int:
        """Scan unified diff hunks in the prompt and compute exact line number for the given pattern."""
        current_new_line = 0
        in_hunk = False
        pattern_lower = pattern.lower()

        for line in prompt.splitlines():
            # Check for hunk header: @@ -old,count +new,count @@
            hunk_match = re.search(r"@@\s*-\d+(?:,\d+)?\s+\+(\d+)(?:,(\d+))?\s*@@", line)
            if hunk_match:
                current_new_line = int(hunk_match.group(1))
                in_hunk = True
                continue

            if in_hunk:
                if line.startswith("+"):
                    if pattern_lower in line.lower():
                        return current_new_line
                    current_new_line += 1
                elif line.startswith("-"):
                    continue
                elif line.startswith(" ") or (line and not line.startswith("+") and not line.startswith("-") and not line.startswith("@@")):
                    if pattern_lower in line.lower():
                        return current_new_line
                    current_new_line += 1

        return default

    def _extract_first_file(self, prompt: str) -> str:
        match = re.search(r"File:\s*([^\s\n\r]+)", prompt)
        if match:
            return match.group(1).strip()
        match = re.search(r"diff --git a/([^\s]+) b/([^\s]+)", prompt)
        if match:
            return match.group(2).strip()
        match = re.search(r"\+\+\+ b/([^\s]+)", prompt)
        if match:
            return match.group(1).strip()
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
