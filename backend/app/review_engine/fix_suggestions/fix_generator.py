"""AI Fix Proposal Generator (Phase 7.3)."""

import difflib
import json
import re
from typing import Dict, Optional

from app.core.logging import logger
from app.review_engine.providers.base import BaseAIProvider
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.schemas import EngineFinding
from app.review_engine.telemetry import instrumented_generate


class FixProposalGenerator:
    """Generates remediation proposals with diff patches, root-cause explanations, and side-effect analysis."""

    def __init__(self, provider: Optional[BaseAIProvider] = None):
        self.provider = provider or get_ai_provider()

    async def generate_fix(
        self,
        finding: EngineFinding,
        file_content: Optional[str] = None,
        custom_instructions: Optional[str] = None,
    ) -> Dict[str, str]:
        """Generate code replacement snippet, unified diff, explanation, and potential side-effects."""
        original_snippet = finding.technical_evidence or f"Line {finding.line_start}"

        # If finding already has structured remediation or snippet from scanners
        default_proposed = finding.remediation_snippet or finding.suggested_remediation

        prompt = f"""You are a Principal Software Security Engineer.
Generate a precise, safe code remediation proposal for the following code finding:
File: {finding.file_path}
Lines: {finding.line_start}-{finding.line_end}
Category: {finding.category}
Severity: {finding.severity}
Title: {finding.title}
Description: {finding.description}
Technical Evidence: {original_snippet}
Suggested Direction: {finding.suggested_remediation}
Custom Instructions: {custom_instructions or 'None'}

Return a JSON object with EXACTLY the following keys:
- "proposed_snippet": The replacement code snippet to replace the original code.
- "explanation": Clear technical explanation of why this fix resolves the issue.
- "potential_side_effects": Analysis of any potential side effects, performance impacts, or API breaking changes.
"""

        try:
            raw_response = await instrumented_generate(
                self.provider,
                prompt=prompt,
                system_prompt="You generate production-quality, minimal side-effect code patches in strict JSON format.",
                json_mode=True,
            )

            # Clean and parse JSON response
            cleaned = re.sub(r"^```(?:json)?\s*", "", raw_response.strip(), flags=re.MULTILINE)
            cleaned = re.sub(r"\s*```$", "", cleaned.strip(), flags=re.MULTILINE)
            data = json.loads(cleaned)

            proposed_snippet = data.get("proposed_snippet", default_proposed)
            explanation = data.get("explanation", f"Remediates {finding.title} by following secure coding guidelines.")
            side_effects = data.get("potential_side_effects", "None identified; changes are localized to the affected block.")
        except Exception as e:
            logger.warning(f"AI provider failed to generate fix; falling back to rule remediation: {e}")
            proposed_snippet = default_proposed or "# TODO: Apply recommended fix"
            explanation = f"Automated remediation derived from rule {finding.rule_id or finding.title}: {finding.suggested_remediation}"
            side_effects = "Verify compatibility with surrounding callers and function signatures."

        # Compute unified diff patch
        diff_patch = self._generate_unified_diff(
            file_path=finding.file_path,
            original=original_snippet,
            proposed=proposed_snippet,
            line_start=finding.line_start,
        )

        return {
            "original_snippet": original_snippet,
            "proposed_snippet": proposed_snippet,
            "diff_patch": diff_patch,
            "explanation": explanation,
            "potential_side_effects": side_effects,
        }

    @staticmethod
    def _generate_unified_diff(file_path: str, original: str, proposed: str, line_start: int) -> str:
        """Create a standard unified git diff string between original and proposed code."""
        orig_lines = original.splitlines(keepends=True)
        prop_lines = proposed.splitlines(keepends=True)

        diff = difflib.unified_diff(
            orig_lines,
            prop_lines,
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
            n=2,
        )
        return "".join(diff) or f"--- a/{file_path}\n+++ b/{file_path}\n@@ -{line_start},1 +{line_start},1 @@\n-{original}\n+{proposed}\n"
