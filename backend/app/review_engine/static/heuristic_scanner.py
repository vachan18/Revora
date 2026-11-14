"""Heuristic Static Security & Quality Scanner."""

import re
import uuid
from typing import List, Tuple

from app.review_engine.schemas import (
    EngineFinding,
    ParsedDiff,
    ReviewCategory,
    Severity,
    ValidationStatus,
)

STATIC_RULES: List[Tuple[str, str, Severity, ReviewCategory, str, str, str]] = [
    # (Regex pattern, Title, Severity, Category, Description, Impact, Remediation)
    (
        r"AKIA[0-9A-Z]{16}",
        "Hardcoded AWS Access Key ID Detected",
        Severity.CRITICAL,
        ReviewCategory.SECURITY,
        "An active AWS Access Key ID appears to be hardcoded in the codebase.",
        "Compromise of this key could allow unauthorized access to cloud infrastructure and data exfiltration.",
        "Remove the access key from source code immediately. Rotate the key in AWS IAM and load it from environment variables or AWS Secrets Manager.",
    ),
    (
        r"gh[pousr]_[A-Za-z0-9_]{36,}",
        "Hardcoded GitHub Personal or App Token Detected",
        Severity.CRITICAL,
        ReviewCategory.SECURITY,
        "A plaintext GitHub Personal Access Token or App Token was found in changed lines.",
        "Attacker gaining access to this repository could impersonate developers or gain write access to code and CI workflows.",
        "Revoke the token immediately on GitHub. Store secrets using repository secrets or vault.",
    ),
    (
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        "Private Cryptographic Key Embedded in Code",
        Severity.CRITICAL,
        ReviewCategory.SECURITY,
        "A private encryption key block was committed directly into the file.",
        "Allows unauthorized parties to decrypt communications, sign tokens, or access restricted servers.",
        "Remove the private key and regenerate all certificates and credentials. Store keys in secure file storage or KMS.",
    ),
    (
        r"(?:eval|exec)\s*\(",
        "Use of Dynamic Code Execution (eval/exec)",
        Severity.CRITICAL,
        ReviewCategory.SECURITY,
        "The code invokes eval() or exec() to evaluate strings dynamically.",
        "If any part of the evaluated expression is influenced by user input, this leads to Remote Code Execution (RCE).",
        "Refactor to avoid dynamic evaluation. Use structured parsers (e.g. ast.literal_eval for safe literals) or standard control flow.",
    ),
    (
        r"(?:subprocess\.(?:Popen|run|call)|os\.system)\s*\([^)]*shell\s*=\s*True",
        "Command Injection Risk via shell=True",
        Severity.HIGH,
        ReviewCategory.SECURITY,
        "Subprocess execution is configured with shell=True, which invokes a system shell.",
        "Unsanitized arguments passed to shell=True allow command chaining and arbitrary system command execution.",
        "Pass arguments as a list without shell=True: subprocess.run(['cmd', arg1, arg2], check=True).",
    ),
    (
        r"(?:SELECT|INSERT|UPDATE|DELETE)\s+.*(?:\{[a-zA-Z0-9_]+\}|\%s\s*\+|f['\"])",
        "Potential SQL Injection via Formatted Query String",
        Severity.CRITICAL,
        ReviewCategory.SECURITY,
        "Raw SQL query constructed using f-strings or string concatenation.",
        "Permits attackers to manipulate SQL logic, bypass authentication, and view or delete database records.",
        "Use parameterized queries or ORM query builders (e.g. text('SELECT ... WHERE id = :id').bindparams(id=val)).",
    ),
    (
        r"pickle\.(?:loads|load)\s*\(",
        "Insecure Deserialization via Python pickle",
        Severity.HIGH,
        ReviewCategory.SECURITY,
        "Untrusted byte streams are deserialized using Python's standard pickle module.",
        "Pickle deserialization allows arbitrary code execution during object reconstitution.",
        "Use safe serialization formats like JSON, Protocol Buffers, or HMAC-signed messages.",
    ),
    (
        r"dangerouslySetInnerHTML\s*=",
        "Potential Cross-Site Scripting (XSS) via dangerouslySetInnerHTML",
        Severity.HIGH,
        ReviewCategory.SECURITY,
        "Direct injection of raw HTML into the DOM bypassing React's built-in escaping.",
        "Untrusted input in HTML can execute malicious JavaScript in user browsers, stealing session cookies and tokens.",
        "Sanitize HTML using DOMPurify before injection, or render standard React JSX components instead.",
    ),
    (
        r"(?:signature|token|secret)\s*==\s*(?:expected|target|auth)",
        "Potential Timing Attack in Secret Comparison",
        Severity.MEDIUM,
        ReviewCategory.SECURITY,
        "Cryptographic secret or signature compared using standard equality operator (==).",
        "Standard string equality terminates at the first mismatching byte, leaking timing information to attackers.",
        "Use constant-time comparison functions like hmac.compare_digest() or crypto.timingSafeEqual().",
    ),
]


class HeuristicScanner:
    @classmethod
    def scan_diff(cls, parsed_diff: ParsedDiff) -> List[EngineFinding]:
        """Run deterministic static heuristic checks against added/modified lines in diff."""
        findings: List[EngineFinding] = []

        for file_diff in parsed_diff.files:
            if file_diff.status == "deleted":
                continue

            for hunk in file_diff.hunks:
                cls._scan_hunk(file_diff.file_path, hunk, findings)

        return findings

    @classmethod
    def _scan_hunk(cls, file_path: str, hunk, findings: List[EngineFinding]) -> None:
        lines = hunk.content.splitlines()
        current_new_line = hunk.new_start

        for line in lines:
            if line.startswith("@@"):
                continue

            is_added = line.startswith("+") and not line.startswith("+++")
            line_content = line[1:] if line.startswith(("+", "-", " ")) else line

            if is_added:
                # Check line against all static rules
                for pattern, title, severity, category, desc, impact, remediation in STATIC_RULES:
                    if re.search(pattern, line_content, re.IGNORECASE):
                        finding = EngineFinding(
                            finding_id=f"static-{uuid.uuid4().hex[:8]}",
                            category=category,
                            severity=severity,
                            file_path=file_path,
                            line_start=current_new_line,
                            line_end=current_new_line,
                            title=title,
                            description=desc,
                            technical_evidence=line_content.strip(),
                            potential_impact=impact,
                            suggested_remediation=remediation,
                            confidence_score=0.95,
                            validation_status=ValidationStatus.VALIDATED,
                            remediation_snippet=remediation,
                        )
                        findings.append(finding)

                current_new_line += 1
            elif line.startswith(" ") or line == "":
                current_new_line += 1
