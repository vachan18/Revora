"""Static Analysis Manager and Orchestration Coordinator."""

import asyncio
import time
from typing import Dict, List, Optional

from app.core.logging import logger
from app.review_engine.schemas import EngineFinding, ParsedDiff
from app.review_engine.static.base import BaseStaticScanner, ScanTarget
from app.review_engine.static.context_validator import ContextValidator
from app.review_engine.static.scanners.bandit_scanner import BanditScanner
from app.review_engine.static.scanners.dependency_scanner import DependencyScanner
from app.review_engine.static.scanners.eslint_scanner import ESLintScanner
from app.review_engine.static.scanners.ruff_scanner import RuffScanner
from app.review_engine.static.scanners.secret_scanner import SecretScanner
from app.review_engine.static.scanners.semgrep_scanner import SemgrepScanner


class StaticAnalysisManager:
    """Orchestrates modular static analysis scanners with concurrency and context validation."""

    def __init__(self, scanners: Optional[List[BaseStaticScanner]] = None):
        self.scanners: List[BaseStaticScanner] = scanners or [
            BanditScanner(),
            RuffScanner(),
            ESLintScanner(),
            SemgrepScanner(),
            SecretScanner(),
            DependencyScanner(),
        ]

    async def scan_diff(self, parsed_diff: ParsedDiff) -> List[EngineFinding]:
        """Execute all relevant scanners against modified hunks in parsed diff."""
        start_time = time.perf_counter()
        targets = self._build_targets_from_diff(parsed_diff)
        if not targets:
            return []

        # Run scanners in parallel across targets
        tasks = []
        for scanner in self.scanners:
            for target in targets:
                if scanner.can_scan(target.file_path, target.language):
                    tasks.append(scanner.scan_target(target))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        raw_findings: List[EngineFinding] = []
        for r in results:
            if isinstance(r, Exception):
                logger.warning(f"Scanner task encountered error: {r}")
            elif isinstance(r, list):
                raw_findings.extend(r)

        # Build file line contexts for context validation
        file_contexts = {t.file_path: t.content.splitlines() for t in targets}

        # Apply Context Validation & False-Positive Reduction
        validated_findings = ContextValidator.filter_and_validate(raw_findings, file_contexts)

        duration_ms = int((time.perf_counter() - start_time) * 1000)
        logger.info(
            f"StaticAnalysisManager completed {len(self.scanners)} scanners in {duration_ms}ms. "
            f"Found {len(validated_findings)} raw findings."
        )

        return validated_findings

    def _build_targets_from_diff(self, parsed_diff: ParsedDiff) -> List[ScanTarget]:
        """Convert ParsedDiff file entries into ScanTarget models with accurate line positioning."""
        targets: List[ScanTarget] = []
        for f in parsed_diff.files:
            if f.status == "deleted":
                continue

            file_lines: Dict[int, str] = {}
            for h in f.hunks:
                curr_line = h.new_start
                for line in h.content.splitlines():
                    if line.startswith("@@"):
                        continue
                    if line.startswith("+") and not line.startswith("+++"):
                        file_lines[curr_line] = line[1:]
                        curr_line += 1
                    elif line.startswith(" "):
                        file_lines[curr_line] = line[1:]
                        curr_line += 1
                    elif line.startswith("-"):
                        continue

            max_line = max(file_lines.keys()) if file_lines else 1
            reconstructed_lines = [file_lines.get(i, "") for i in range(1, max_line + 1)]
            full_snippet = "\n".join(reconstructed_lines)

            targets.append(
                ScanTarget(
                    file_path=f.file_path,
                    language=f.language,
                    content=full_snippet,
                    changed_lines=f.all_changed_lines,
                    hunks=f.hunks,
                    is_full_file=False,
                )
            )
        return targets

    def get_scanner_status(self) -> List[Dict]:
        """Return metadata for all registered static analysis scanners."""
        status_list = []
        for scanner in self.scanners:
            status_list.append({
                "tool": scanner.tool.value,
                "name": scanner.name,
                "supported_languages": sorted(list(scanner.supported_languages)),
                "supported_extensions": sorted(list(scanner.supported_extensions)),
            })
        return status_list
