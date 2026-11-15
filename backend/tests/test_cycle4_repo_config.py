"""Tests for Issue #62: In-Repository Review Configuration Parser (.revora.yml)."""

import pytest

from app.review_engine.orchestrator import ReviewOrchestrator
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.repo_config import RepoConfigParser, RepoConfigSchema


def test_repo_config_valid_yaml():
    """Verify standard valid .revora.yml content parses accurately."""
    sample_yaml = """
version: 1
ignore:
  - "generated/**"
  - "docs/**"
  - "*.lock"
rules:
  security: strict
  performance: normal
  style: ignore
confidence_threshold: 0.85
min_severity: high
providers:
  primary: "anthropic"
  fallback:
    - "openai"
    - "gemini"
"""
    config, warning = RepoConfigParser.parse_yaml_content(sample_yaml)
    assert warning is None
    assert config.version == 1
    assert "generated/**" in config.ignore
    assert config.rules.security == "strict"
    assert config.confidence_threshold == 0.85
    assert config.min_severity == "high"
    assert config.providers.primary == "anthropic"
    assert config.providers.fallback == ["openai", "gemini"]


def test_repo_config_invalid_yaml_safe_fallback():
    """Verify malformed YAML syntax falls back gracefully to defaults with a clear warning."""
    malformed_yaml = """
version: [unclosed list
rules: : : broken
"""
    config, warning = RepoConfigParser.parse_yaml_content(malformed_yaml)
    assert warning is not None
    assert "Invalid YAML in .revora.yml" in warning
    # Defaults preserved
    assert config.confidence_threshold == 0.70
    assert config.rules.security == "strict"


def test_is_path_ignored_glob_patterns():
    """Verify path matching matches wildcards, directory prefixes, and exact names."""
    ignore_patterns = ["generated/**", "docs/**", "*.lock", "vendor/*"]

    assert RepoConfigParser.is_path_ignored("generated/models/user.py", ignore_patterns) is True
    assert RepoConfigParser.is_path_ignored("docs/architecture.md", ignore_patterns) is True
    assert RepoConfigParser.is_path_ignored("poetry.lock", ignore_patterns) is True
    assert RepoConfigParser.is_path_ignored("vendor/lib.py", ignore_patterns) is True

    # Genuine source files should NOT be ignored
    assert RepoConfigParser.is_path_ignored("backend/app/main.py", ignore_patterns) is False
    assert RepoConfigParser.is_path_ignored("frontend/src/App.tsx", ignore_patterns) is False


def test_orchestrator_filters_ignored_paths():
    """Verify ReviewOrchestrator excludes files matched by .revora.yml ignore rules."""
    diff_text = """diff --git a/docs/readme.md b/docs/readme.md
new file mode 100644
--- /dev/null
+++ b/docs/readme.md
@@ -0,0 +1,5 @@
+# Documentation
diff --git a/app/core.py b/app/core.py
--- a/app/core.py
+++ b/app/core.py
@@ -1,2 +1,3 @@
 def compute():
+    return 42
"""
    parsed = DiffParser.parse_diff(diff_text)
    orchestrator = ReviewOrchestrator(MockAIProvider())

    bounded = orchestrator.build_bounded_context(parsed, ignore_patterns=["docs/**"])
    file_paths = [f.file_path for f in bounded]

    assert "app/core.py" in file_paths
    assert "docs/readme.md" not in file_paths
