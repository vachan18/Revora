"""Unified Git Diff Parser."""

import os
import re
from typing import Iterable, List, Optional

from app.review_engine.schemas import DiffHunk, ParsedDiff, ParsedFileDiff

LANGUAGE_MAP = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".go": "go",
    ".java": "java",
    ".rs": "rust",
    ".sql": "sql",
    ".rb": "ruby",
    ".php": "php",
    ".cpp": "cpp",
    ".c": "c",
    ".h": "c",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".json": "json",
    ".md": "markdown",
    ".sh": "bash",
}

HUNK_HEADER_REGEX = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


class DiffParser:
    @staticmethod
    def detect_language(file_path: str) -> str:
        _, ext = os.path.splitext(file_path.lower())
        return LANGUAGE_MAP.get(ext, "unknown")

    @classmethod
    def parse_diff(cls, diff_text: str) -> ParsedDiff:
        """Parse full raw unified diff string into structured representation."""
        if not diff_text or not diff_text.strip():
            return ParsedDiff(files=[], total_additions=0, total_deletions=0)

        # Split diff into file chunks by "diff --git"
        raw_files = re.split(r"(?=diff --git )", diff_text)
        parsed_files: List[ParsedFileDiff] = []

        total_adds = 0
        total_dels = 0

        for chunk in raw_files:
            if not chunk.strip().startswith("diff --git"):
                # Handle unified diff without 'diff --git' prefix
                if ("--- " in chunk or "+++ " in chunk) and "@@ " in chunk:
                    parsed_file = cls._parse_file_chunk(chunk)
                    if parsed_file:
                        parsed_files.append(parsed_file)
                        total_adds += parsed_file.additions
                        total_dels += parsed_file.deletions
                continue

            parsed_file = cls._parse_file_chunk(chunk)
            if parsed_file:
                parsed_files.append(parsed_file)
                total_adds += parsed_file.additions
                total_dels += parsed_file.deletions

        return ParsedDiff(
            files=parsed_files,
            total_additions=total_adds,
            total_deletions=total_dels,
        )

    @classmethod
    def filter_diff_to_files(cls, diff_text: str, paths: Iterable[str]) -> str:
        """Return only the per-file sections of a unified diff whose (new or old) path is in ``paths``.

        Sections are kept verbatim, so line numbers stay relative to the original diff base.
        """
        wanted = set(paths)
        if not diff_text or not wanted:
            return ""
        kept: List[str] = []
        for chunk in re.split(r"(?=^diff --git )", diff_text, flags=re.MULTILINE):
            if not chunk.startswith("diff --git "):
                continue
            parsed = cls._parse_file_chunk(chunk)
            if parsed and (parsed.file_path in wanted or (parsed.old_path and parsed.old_path in wanted)):
                kept.append(chunk)
        return "".join(kept)

    @classmethod
    def _parse_file_chunk(cls, chunk: str) -> Optional[ParsedFileDiff]:
        lines = chunk.splitlines()
        file_path = None
        old_path = None
        status = "modified"

        # Look for headers
        for line in lines[:10]:
            if line.startswith("--- a/"):
                old_path = line[6:]
            elif line.startswith("--- /dev/null"):
                status = "added"
            elif line.startswith("+++ b/"):
                file_path = line[6:]
            elif line.startswith("+++ /dev/null"):
                status = "deleted"
                file_path = old_path

        # Fallback if no --- / +++ (e.g. diff --git a/path b/path)
        if not file_path and lines:
            git_header_match = re.match(r"^diff --git a/(.*) b/(.*)$", lines[0])
            if git_header_match:
                file_path = git_header_match.group(2)
                old_path = git_header_match.group(1)

        if not file_path:
            return None

        language = cls.detect_language(file_path)
        hunks: List[DiffHunk] = []
        all_changed_lines: List[int] = []
        additions = 0
        deletions = 0

        current_hunk: Optional[DiffHunk] = None
        current_new_line = 0

        for line in lines:
            hunk_match = HUNK_HEADER_REGEX.match(line)
            if hunk_match:
                if current_hunk:
                    hunks.append(current_hunk)

                old_start = int(hunk_match.group(1))
                old_lines = int(hunk_match.group(2) or 1)
                new_start = int(hunk_match.group(3))
                new_lines = int(hunk_match.group(4) or 1)
                header = line

                current_new_line = new_start
                current_hunk = DiffHunk(
                    old_start=old_start,
                    old_lines=old_lines,
                    new_start=new_start,
                    new_lines=new_lines,
                    header=header,
                    content=line + "\n",
                    changed_line_numbers=[],
                )
                continue

            if current_hunk is not None:
                current_hunk.content += line + "\n"
                if line.startswith("+") and not line.startswith("+++"):
                    additions += 1
                    current_hunk.changed_line_numbers.append(current_new_line)
                    all_changed_lines.append(current_new_line)
                    current_new_line += 1
                elif line.startswith("-") and not line.startswith("---"):
                    deletions += 1
                elif line.startswith(" ") or line == "":
                    current_new_line += 1

        if current_hunk:
            hunks.append(current_hunk)

        return ParsedFileDiff(
            file_path=file_path,
            old_path=old_path,
            status=status,
            language=language,
            hunks=hunks,
            additions=additions,
            deletions=deletions,
            all_changed_lines=all_changed_lines,
        )
