"""Static Analysis Manager and Orchestration Coordinator."""

import asyncio
import time
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.logging import logger
from app.review_engine.schemas import (
    EngineFinding,
    ParsedDiff,
    ReviewCategory,
    Severity,
    ValidationStatus,
)
from app.review_engine.static.base import BaseStaticScanner, ScanTarget
from app.review_engine.static.context_validator import ContextValidator
from app.review_engine.static.sandbox import SafeSandbox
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
        self._skipped_file_findings: List[EngineFinding] = []

    async def scan_diff(self, parsed_diff: ParsedDiff) -> List[EngineFinding]:
        """Execute all relevant scanners against modified hunks in parsed diff."""
        start_time = time.perf_counter()
        self._skipped_file_findings = []

        # 1. Diff-level pre-flight line limit gate (Issue #52)
        total_lines = parsed_diff.total_additions + parsed_diff.total_deletions
        max_diff_lines = getattr(settings, "MAX_DIFF_LINES", 50_000)
        if total_lines > max_diff_lines:
            logger.warning(
                f"Diff size ({total_lines} lines) exceeds safety limit of {max_diff_lines} lines. "
                "Static analysis safely skipped to prevent resource exhaustion."
            )
            return [
                EngineFinding(
                    finding_id=f"gate-diff-limit-{int(time.time())}",
                    category=ReviewCategory.CODE_QUALITY,
                    severity=Severity.LOW,
                    file_path=parsed_diff.files[0].file_path if parsed_diff.files else "diff",
                    line_start=1,
                    line_end=1,
                    title="Static Analysis Skipped: Diff Line Limit Exceeded",
                    description=(
                        f"Diff contains {total_lines} changed lines, exceeding the safety threshold of "
                        f"{max_diff_lines} lines. Static scanning was skipped to prevent CPU exhaustion."
                    ),
                    technical_evidence=f"Total changed lines: {total_lines} (threshold: {max_diff_lines})",
                    potential_impact="Automated static security and linting checks were skipped for this large diff.",
                    suggested_remediation="Break down large PRs into smaller, reviewable increments.",
                    confidence_score=1.0,
                    validation_status=ValidationStatus.VALIDATED,
                )
            ]

        # 2. Build target models with file size and line gates
        targets = self._build_targets_from_diff(parsed_diff)
        if not targets and not self._skipped_file_findings:
            return []

        # 3. Run scanners in parallel across targets with concurrency semaphore and 10s deadline
        tasks = []
        for scanner in self.scanners:
            for target in targets:
                if scanner.can_scan(target.file_path, target.language):
                    tasks.append(self._execute_scanner_task(scanner, target))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        raw_findings: List[EngineFinding] = list(self._skipped_file_findings)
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

    async def _execute_scanner_task(
        self, scanner: BaseStaticScanner, target: ScanTarget
    ) -> List[EngineFinding]:
        """Execute a scanner with concurrency throttling and a strict timeout deadline."""
        timeout = settings.SCANNER_TIMEOUT_SECONDS
        async with SafeSandbox.get_semaphore():
            try:
                return await asyncio.wait_for(scanner.scan_target(target), timeout=timeout)
            except asyncio.TimeoutError:
                logger.warning(
                    f"Scanner '{scanner.name}' timed out after {timeout}s scanning '{target.file_path}'. Terminating safely."
                )
                return []
            except Exception as e:
                logger.warning(f"Scanner '{scanner.name}' failed on '{target.file_path}': {e}")
                return []

    def _build_targets_from_diff(self, parsed_diff: ParsedDiff) -> List[ScanTarget]:
        """Convert ParsedDiff file entries into ScanTarget models with accurate line positioning and file-size gates."""
        targets: List[ScanTarget] = []
        max_file_bytes = getattr(settings, "MAX_SCAN_FILE_SIZE", 1024 * 1024)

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

            # Pre-flight gate: file size and line count check (Issue #52)
            content_bytes = len(full_snippet.encode("utf-8", errors="ignore"))
            line_count = len(reconstructed_lines)
            if content_bytes > max_file_bytes or line_count > settings.MAX_SCAN_FILE_LINES:
                logger.warning(
                    f"Pre-flight gate: Skipping oversized file '{f.file_path}' "
                    f"({content_bytes} bytes, {line_count} lines)."
                )
                self._skipped_file_findings.append(
                    EngineFinding(
                        finding_id=f"gate-file-limit-{abs(hash(f.file_path))}",
                        category=ReviewCategory.CODE_QUALITY,
                        severity=Severity.LOW,
                        file_path=f.file_path,
                        line_start=1,
                        line_end=1,
                        title=f"Static Analysis Skipped: File Limit Exceeded ({f.file_path})",
                        description=(
                            f"File '{f.file_path}' exceeds the maximum allowed static scan limits "
                            f"({content_bytes} bytes / {line_count} lines). Static analysis was skipped."
                        ),
                        technical_evidence=f"File size: {content_bytes} bytes (limit: {max_file_bytes}), Lines: {line_count}",
                        potential_impact="Potential security issues or bugs in this file were not analyzed.",
                        suggested_remediation="Exclude generated, minified, or large test files from static scanning.",
                        confidence_score=1.0,
                        validation_status=ValidationStatus.VALIDATED,
                    )
                )
                continue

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

        # Cap scanned files: webhook/Celery diffs bypass the API schema's file limit (Issue #106)
        max_files = settings.MAX_DIFF_FILES
        if len(targets) > max_files:
            skipped = len(targets) - max_files
            logger.warning(f"Pre-flight gate: {skipped} files beyond the {max_files}-file scan limit were skipped.")
            self._skipped_file_findings.append(
                EngineFinding(
                    finding_id=f"gate-file-count-{int(time.time())}",
                    category=ReviewCategory.CODE_QUALITY,
                    severity=Severity.LOW,
                    file_path=targets[max_files].file_path,
                    line_start=1,
                    line_end=1,
                    title="Static Analysis Skipped: File Count Limit Exceeded",
                    description=(
                        f"Diff contains {len(targets)} scannable files, exceeding the limit of {max_files}. "
                        f"Static analysis was skipped for the remaining {skipped} files."
                    ),
                    technical_evidence=f"Scannable files: {len(targets)} (limit: {max_files})",
                    potential_impact="Potential security issues or bugs in the skipped files were not analyzed.",
                    suggested_remediation="Break down large PRs into smaller, reviewable increments.",
                    confidence_score=1.0,
                    validation_status=ValidationStatus.VALIDATED,
                )
            )
            targets = targets[:max_files]
        return targets

    def get_scanner_status(self) -> List[Dict[str, Any]]:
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
