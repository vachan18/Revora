"""In-Repository Review Configuration Parser (.revora.yml) (Issue #62)."""

from __future__ import annotations

import fnmatch
from typing import Any, List, Optional

import yaml
from pydantic import BaseModel, Field, field_validator

from app.core.logging import logger


class RuleStrictness(BaseModel):
    security: str = "strict"      # strict, normal, lenient, ignore
    performance: str = "normal"
    architecture: str = "normal"
    code_quality: str = "normal"
    style: str = "ignore"


class ProviderConfig(BaseModel):
    primary: Optional[str] = "gemini"
    fallback: List[str] = Field(default_factory=lambda: ["anthropic", "openai", "groq"])


class RepoConfigSchema(BaseModel):
    version: int = Field(default=1, ge=1)
    ignore: List[str] = Field(default_factory=lambda: [
        "generated/**",
        "docs/**",
        "*.min.js",
        "*.min.css",
        "*.lock",
        "node_modules/**",
        "dist/**",
        "build/**",
    ])
    rules: RuleStrictness = Field(default_factory=RuleStrictness)
    confidence_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    min_severity: str = Field(default="low")
    max_files_limit: int = Field(default=50, ge=1, le=200)
    custom_instructions: Optional[str] = None
    providers: ProviderConfig = Field(default_factory=ProviderConfig)

    @field_validator("min_severity")
    @classmethod
    def validate_min_severity(cls, v: str) -> str:
        valid = {"critical", "high", "medium", "low", "info"}
        if v.lower() not in valid:
            return "low"
        return v.lower()


class RepoConfigParser:
    """Parses and validates in-repository .revora.yml configuration files."""

    CONFIG_FILENAMES = [".revora.yml", ".revora.yaml", "revora.yml", "revora.yaml"]

    @classmethod
    def parse_yaml_content(cls, raw_yaml: str) -> Tuple_Result:
        """Parse raw YAML string into RepoConfigSchema, returning (config, warning_message)."""
        if not raw_yaml or not raw_yaml.strip():
            return RepoConfigSchema(), None

        try:
            data = yaml.safe_load(raw_yaml)
            if not isinstance(data, dict):
                return (
                    RepoConfigSchema(),
                    "Warning: .revora.yml root must be a YAML mapping/dictionary. Using default review configuration.",
                )

            config = RepoConfigSchema(**data)
            return config, None
        except yaml.YAMLError as y_err:
            warning = f"Warning: Invalid YAML in .revora.yml: {y_err}. Falling back to default configuration."
            logger.warning(warning)
            return RepoConfigSchema(), warning
        except Exception as v_err:
            warning = f"Warning: Schema validation error in .revora.yml: {v_err}. Falling back to default configuration."
            logger.warning(warning)
            return RepoConfigSchema(), warning

    @classmethod
    def is_path_ignored(cls, file_path: str, ignore_patterns: List[str]) -> bool:
        """Check if a file path matches any glob/wildcard ignore pattern."""
        normalized_path = file_path.strip().replace("\\", "/").lstrip("/")
        for pattern in ignore_patterns:
            norm_pattern = pattern.strip().replace("\\", "/").lstrip("/")
            # Match directly or using fnmatch
            if fnmatch.fnmatch(normalized_path, norm_pattern):
                return True
            if norm_pattern.endswith("/**"):
                dir_prefix = norm_pattern[:-3]
                if normalized_path == dir_prefix or normalized_path.startswith(dir_prefix + "/"):
                    return True
            if fnmatch.fnmatch(normalized_path.split("/")[-1], norm_pattern):
                return True
        return False

    @classmethod
    def merge_with_db_configuration(
        cls,
        repo_config: RepoConfigSchema,
        db_config: Optional[Any] = None,
    ) -> RepoConfigSchema:
        """Merge in-repo .revora.yml with database ReviewConfiguration, giving precedence to in-repo config."""
        if not db_config:
            return repo_config

        # If in-repo specified custom instructions, keep it; else fallback to DB
        merged = repo_config.model_copy(deep=True)
        if not merged.custom_instructions and getattr(db_config, "custom_instructions", None):
            merged.custom_instructions = db_config.custom_instructions

        # Merge ignore paths
        db_ignores = getattr(db_config, "ignore_paths", None)
        if db_ignores:
            db_patterns = [p.strip() for p in db_ignores.split(",") if p.strip()]
            for p in db_patterns:
                if p not in merged.ignore:
                    merged.ignore.append(p)

        # Merge min severity if DB configured and repo is at default
        db_severity = getattr(db_config, "min_severity_to_comment", None)
        if db_severity and merged.min_severity == "low":
            merged.min_severity = db_severity.lower()

        # Merge provider if DB configured
        db_provider = getattr(db_config, "ai_providers", None)
        if db_provider and getattr(merged.providers, "primary", None) == "gemini":
            merged.providers.primary = db_provider

        # Merge max files limit
        db_max_files = getattr(db_config, "max_files_limit", None)
        if db_max_files:
            merged.max_files_limit = db_max_files

        return merged


# Type alias for cleaner method signatures
Tuple_Result = tuple[RepoConfigSchema, Optional[str]]
