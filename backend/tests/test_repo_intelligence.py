"""Unit Tests for Bounded Repository Intelligence & Context Retrieval (Phase 7.2)."""

import os
import pytest
from app.review_engine.repo_intelligence.analyzer import RepoIntelligenceAnalyzer
from app.review_engine.repo_intelligence.schemas import RepositoryIntelligence


def test_repo_intelligence_manifest_and_symbol_detection(tmp_path):
    # Setup temporary simulated repository
    root = str(tmp_path)

    # 1. Manifest: package.json
    pkg_json = tmp_path / "package.json"
    pkg_json.write_text('{"name": "demo-app", "dependencies": {"react": "^18.2.0", "vite": "^5.0.0"}}', encoding="utf-8")

    # 2. Config: tsconfig.json
    tsconfig = tmp_path / "tsconfig.json"
    tsconfig.write_text('{"compilerOptions": {"strict": true}}', encoding="utf-8")

    # 3. Source file: auth.py
    src_file = tmp_path / "auth.py"
    src_file.write_text("def verify_credentials(user, password):\n    return True\n\nclass AuthManager:\n    pass\n", encoding="utf-8")

    intel = RepoIntelligenceAnalyzer.analyze_repository(
        root_path=root,
        changed_files=["auth.py"],
    )

    assert isinstance(intel, RepositoryIntelligence)
    assert "TypeScript/JavaScript" in intel.primary_languages or "Python" in intel.primary_languages
    assert any(f.name == "react" for f in intel.detected_frameworks)
    assert any(f.name == "vite" for f in intel.detected_frameworks)
    assert any(c.tool == "typescript" for c in intel.conventions)

    # Verify extracted symbols
    symbols = {s.symbol_name for s in intel.related_symbols}
    assert "verify_credentials" in symbols
    assert "AuthManager" in symbols

    # Verify bounded prompt context
    prompt = intel.to_prompt_context(max_chars=1000)
    assert "Repository Architecture & Intelligence" in prompt
    assert "react" in prompt.lower()
    assert len(prompt) <= 1000


def test_repo_intelligence_virtual_contents_fallback():
    virtual_files = {
        "pyproject.toml": "[project]\ndependencies = ['fastapi>=0.100', 'pytest>=8.0']",
        "service.py": "def process_payment(amount, token):\n    return 'success'\n",
    }

    intel = RepoIntelligenceAnalyzer.analyze_repository(
        root_path="/virtual/non_existent_path",
        changed_files=["service.py"],
        file_contents=virtual_files,
    )

    assert "Python" in intel.primary_languages
    assert any(f.name == "fastapi" for f in intel.detected_frameworks)
    assert any(f.name == "pytest" for f in intel.detected_frameworks)
    assert any(s.symbol_name == "process_payment" for s in intel.related_symbols)
    assert intel.is_bounded is True
