"""Base Review Agent for specialized code inspection."""

from abc import ABC, abstractmethod
from typing import List, Optional
from app.review_engine.schemas import EngineFinding, ParsedFileDiff


class BaseReviewAgent(ABC):
    def __init__(self, agent_name: str, category: str):
        self.agent_name = agent_name
        self.category = category

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """Specialized prompt guiding the agent's inspection domain."""
        pass

    def build_file_prompt(self, file_diff: ParsedFileDiff) -> str:
        """Format diff context for the agent."""
        changed_lines_str = ", ".join(str(l) for l in file_diff.all_changed_lines[:50])
        if len(file_diff.all_changed_lines) > 50:
            changed_lines_str += f" ... (+{len(file_diff.all_changed_lines) - 50} more)"

        hunk_texts = []
        for hunk in file_diff.hunks:
            hunk_texts.append(f"{hunk.header}\n{hunk.content}")

        diff_snippet = "\n".join(hunk_texts)

        return (
            f"File: {file_diff.file_path}\n"
            f"Language: {file_diff.language}\n"
            f"Status: {file_diff.status}\n"
            f"Added/Modified Lines to inspect: [{changed_lines_str}]\n\n"
            f"Diff Hunks:\n```\n{diff_snippet}\n```\n"
        )
