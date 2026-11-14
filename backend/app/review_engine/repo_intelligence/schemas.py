"""Repository Intelligence Schemas (Phase 7.2)."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class FrameworkDetection(BaseModel):
    name: str
    category: str  # backend, frontend, test, orm
    version: Optional[str] = None
    manifest_source: str


class CodingConvention(BaseModel):
    tool: str  # eslint, ruff, tsconfig, black, prettier
    config_file: str
    key_rules: List[str] = Field(default_factory=list)


class RelatedSymbol(BaseModel):
    file_path: str
    symbol_name: str
    symbol_type: str  # function, class, interface
    signature: str


class RepositoryIntelligence(BaseModel):
    """Bounded, compact architectural summary of a repository for AI reviews."""
    root_path: str
    primary_languages: List[str] = Field(default_factory=list)
    top_directories: List[str] = Field(default_factory=list)
    detected_frameworks: List[FrameworkDetection] = Field(default_factory=list)
    key_dependencies: List[str] = Field(default_factory=list)
    conventions: List[CodingConvention] = Field(default_factory=list)
    related_symbols: List[RelatedSymbol] = Field(default_factory=list)
    token_budget_used: int = 0
    is_bounded: bool = True

    def to_prompt_context(self, max_chars: int = 4000) -> str:
        """Format a bounded markdown snippet suitable for injection into an LLM prompt."""
        lines = [
            "### Repository Architecture & Intelligence (Bounded Context)",
            f"- **Primary Languages:** {', '.join(self.primary_languages) or 'Unknown'}",
            f"- **Key Directories:** {', '.join(self.top_directories[:6]) or 'Root'}",
        ]

        if self.detected_frameworks:
            fw_list = [f"{f.name} ({f.category})" for f in self.detected_frameworks[:6]]
            lines.append(f"- **Frameworks:** {', '.join(fw_list)}")

        if self.conventions:
            conv_list = [f"{c.tool} via {c.config_file}" for c in self.conventions[:4]]
            lines.append(f"- **Coding Standards:** {', '.join(conv_list)}")

        if self.key_dependencies:
            deps_sample = self.key_dependencies[:10]
            lines.append(f"- **Core Dependencies:** {', '.join(deps_sample)}")

        if self.related_symbols:
            lines.append("- **Relevant Codebase Symbols:**")
            for sym in self.related_symbols[:5]:
                lines.append(f"  - `{sym.symbol_name}` ({sym.symbol_type}) in `{sym.file_path}`: `{sym.signature}`")

        rendered = "\n".join(lines)
        if len(rendered) > max_chars:
            rendered = rendered[:max_chars - 30] + "\n...[truncated for bounds]"
        return rendered
