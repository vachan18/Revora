"""Base Interface and Contracts for Deterministic Static Analysis Scanners."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import List, Optional, Set

from pydantic import BaseModel, Field

from app.review_engine.schemas import DiffHunk, EngineFinding, ParsedDiff


class ScannerTool(str, Enum):
    BANDIT = "bandit"
    RUFF = "ruff"
    ESLINT = "eslint"
    SEMGREP = "semgrep"
    SECRETS = "secret_scanner"
    DEPENDENCIES = "dependency_scanner"


class ScanTarget(BaseModel):
    """File target to be analyzed by static scanners."""
    file_path: str
    language: str = "unknown"
    content: str = ""
    changed_lines: List[int] = Field(default_factory=list)
    hunks: List[DiffHunk] = Field(default_factory=list)
    is_full_file: bool = False


class BaseStaticScanner(ABC):
    """Abstract Base Class for all REVORA static security & quality scanners."""

    tool: ScannerTool
    name: str
    supported_languages: Set[str] = set()
    supported_extensions: Set[str] = set()

    def can_scan(self, file_path: str, language: Optional[str] = None) -> bool:
        """Determine if this scanner supports the specified file path or language."""
        if not file_path:
            return False

        lower_path = file_path.lower()
        has_ext = any(lower_path.endswith(ext.lower()) for ext in self.supported_extensions)
        if has_ext:
            return True

        if language and language.lower() in self.supported_languages:  # noqa: SIM103
            return True

        return False

    @abstractmethod
    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        """Execute static scan on a single target and return normalized findings."""
        pass

    async def scan_diff(self, parsed_diff: ParsedDiff) -> List[EngineFinding]:
        """Convenience method to scan all matching files in a parsed diff."""
        findings: List[EngineFinding] = []
        for f in parsed_diff.files:
            if f.status == "deleted":
                continue
            if not self.can_scan(f.file_path, f.language):
                continue

            # Reconstruct content from hunks
            hunk_contents = []
            for h in f.hunks:
                hunk_contents.append(h.content)
            full_snippet = "\n".join(hunk_contents)

            target = ScanTarget(
                file_path=f.file_path,
                language=f.language,
                content=full_snippet,
                changed_lines=f.all_changed_lines,
                hunks=f.hunks,
                is_full_file=False,
            )
            file_findings = await self.scan_target(target)
            findings.extend(file_findings)

        return findings

