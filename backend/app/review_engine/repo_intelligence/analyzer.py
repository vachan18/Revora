"""Bounded Repository Context Analyzer (Phase 7.2)."""

import ast
import json
import os
import re
from typing import Any, Dict, List, Optional, Set

from app.core.logging import logger
from app.review_engine.repo_intelligence.schemas import (
    CodingConvention,
    FrameworkDetection,
    RelatedSymbol,
    RepositoryIntelligence,
)


class RepoIntelligenceAnalyzer:
    """Extracts bounded architectural metadata, frameworks, conventions, and symbols without loading full repositories."""

    MAX_CONTEXT_CHARS = 4000

    FRAMEWORK_SIGNATURES = [
        ("fastapi", "backend", ["fastapi", "from fastapi import"]),
        ("django", "backend", ["django", "django.db", "django.urls"]),
        ("flask", "backend", ["flask", "from flask import"]),
        ("react", "frontend", ["react", "from 'react'", "import React"]),
        ("vite", "frontend", ["vite", "vite.config"]),
        ("next", "frontend", ["next", "next/router", "next/navigation"]),
        ("pytest", "test", ["pytest", "def test_"]),
        ("sqlalchemy", "orm", ["sqlalchemy", "Mapped[", "mapped_column"]),
        ("express", "backend", ["express", "require('express')"]),
    ]

    @classmethod
    def analyze_repository(
        cls,
        root_path: str,
        changed_files: Optional[List[str]] = None,
        file_contents: Optional[Dict[str, str]] = None,
        read_disk: bool = True,
    ) -> RepositoryIntelligence:
        """Perform lightweight, bounded inspection of project structure and dependencies.

        With ``read_disk=False`` only ``file_contents`` is inspected; nothing under ``root_path`` is touched. Callers
        acting for an untrusted client (MCP) must use it so a client cannot probe the server filesystem.
        """
        contents = file_contents or {}
        changed = changed_files or []

        languages: Set[str] = set()
        top_dirs: Set[str] = set()
        frameworks: List[FrameworkDetection] = []
        key_deps: List[str] = []
        conventions: List[CodingConvention] = []
        symbols: List[RelatedSymbol] = []

        # 1. Inspect on-disk repository root if available
        if read_disk and os.path.exists(root_path) and os.path.isdir(root_path):
            try:
                for entry in os.scandir(root_path):
                    if entry.is_dir() and not entry.name.startswith((".", "node_modules", "venv", "__pycache__", "dist")):
                        top_dirs.add(entry.name)
            except Exception as e:
                logger.warning(f"Error scanning directory entries in {root_path}: {e}")

        # 2. Inspect manifest files in repository or virtual contents
        manifest_files = [
            "package.json", "pyproject.toml", "requirements.txt",
            "backend/pyproject.toml", "frontend/package.json"
        ]

        abs_root = os.path.abspath(root_path)
        for mf in manifest_files:
            file_text = contents.get(mf)
            full_path = os.path.abspath(os.path.join(root_path, mf))
            if not full_path.startswith(os.path.join(abs_root, "")):
                continue
            if read_disk and file_text is None and os.path.exists(full_path):
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        file_text = f.read()
                except Exception:
                    file_text = None

            if file_text:
                cls._parse_manifest(mf, file_text, frameworks, key_deps, languages)

        # 3. Detect coding conventions from config files
        config_candidates = [
            ("ruff", "ruff.toml"),
            ("ruff", "pyproject.toml"),
            ("eslint", ".eslintrc.json"),
            ("eslint", ".eslintrc.js"),
            ("typescript", "tsconfig.json"),
            ("prettier", ".prettierrc"),
        ]
        for tool, cfg in config_candidates:
            cfg_path = os.path.join(root_path, cfg)
            has_cfg = cfg in contents or (read_disk and os.path.exists(cfg_path))
            if has_cfg and not any(c.tool == tool for c in conventions):
                conventions.append(CodingConvention(tool=tool, config_file=cfg, key_rules=["standard-ruleset"]))

        # 4. Extract symbols from changed files
        for fpath in changed[:5]:
            code = contents.get(fpath)
            full_code_path = os.path.abspath(os.path.join(root_path, fpath))
            if not full_code_path.startswith(os.path.join(abs_root, "")):  # separator-aware: /repo must not match /repo-x
                continue
            if read_disk and code is None and os.path.exists(full_code_path):
                try:
                    with open(full_code_path, "r", encoding="utf-8", errors="ignore") as f:
                        code = f.read()
                except Exception:
                    code = None

            if code and fpath.endswith(".py"):
                languages.add("Python")
                cls._extract_python_symbols(fpath, code, symbols)
            elif code and fpath.endswith((".ts", ".tsx", ".js", ".jsx")):
                languages.add("TypeScript" if fpath.endswith((".ts", ".tsx")) else "JavaScript")
                cls._extract_js_symbols(fpath, code, symbols)

        if not languages:
            languages.add("Python")

        intel = RepositoryIntelligence(
            root_path=root_path,
            primary_languages=sorted(list(languages)),
            top_directories=sorted(list(top_dirs)),
            detected_frameworks=frameworks[:8],
            key_dependencies=sorted(list(set(key_deps)))[:15],
            conventions=conventions[:5],
            related_symbols=symbols[:8],
            is_bounded=True,
        )

        rendered = intel.to_prompt_context(cls.MAX_CONTEXT_CHARS)
        intel.token_budget_used = len(rendered.split())
        return intel

    @classmethod
    async def analyze_repository_with_cache(
        cls,
        root_path: str,
        changed_files: Optional[List[str]] = None,
        file_contents: Optional[Dict[str, str]] = None,
        repository_id: Optional[str] = None,
        pr_number: Optional[int] = None,
        is_synchronize: bool = False,
        cache_manager: Optional[Any] = None,
    ) -> RepositoryIntelligence:
        """Perform cached, incremental differential AST repository analysis."""
        from app.review_engine.repo_intelligence.context_cache import ContextCacheManager

        mgr = cache_manager or ContextCacheManager()

        if repository_id and pr_number:
            cached_intel = await mgr.get_cached_context(repository_id, pr_number)
            if cached_intel and is_synchronize:
                # Differential update: keep base architecture, only re-evaluate symbols for changed_files
                differential_symbols: List[RelatedSymbol] = []
                contents = file_contents or {}
                changed = changed_files or []
                abs_root = os.path.abspath(root_path)  # noqa: ASYNC240

                for fpath in changed[:5]:
                    code = contents.get(fpath)
                    full_code_path = os.path.abspath(os.path.join(root_path, fpath))  # noqa: ASYNC240
                    if not full_code_path.startswith(os.path.join(abs_root, "")):  # separator-aware: /repo must not match /repo-x
                        continue
                    if code is None and os.path.exists(full_code_path):  # noqa: ASYNC240
                        try:
                            with open(full_code_path, "r", encoding="utf-8", errors="ignore") as f:  # noqa: ASYNC230
                                code = f.read()
                        except Exception:
                            code = None

                    if code and fpath.endswith(".py"):
                        cls._extract_python_symbols(fpath, code, differential_symbols)
                    elif code and fpath.endswith((".ts", ".tsx", ".js", ".jsx")):
                        cls._extract_js_symbols(fpath, code, differential_symbols)

                # Merge symbols
                existing_symbols = [s for s in cached_intel.related_symbols if s.file_path not in set(changed)]
                merged_symbols = (differential_symbols + existing_symbols)[:8]
                cached_intel.related_symbols = merged_symbols

                rendered = cached_intel.to_prompt_context(cls.MAX_CONTEXT_CHARS)
                cached_intel.token_budget_used = len(rendered.split())

                await mgr.store_cached_context(repository_id, pr_number, cached_intel)
                logger.info(f"Reused cached PR context for repo {repository_id} PR #{pr_number} with differential AST update")
                return cached_intel

        # Full analysis
        intel = cls.analyze_repository(root_path, changed_files, file_contents)
        if repository_id and pr_number:
            await mgr.store_cached_context(repository_id, pr_number, intel)
        return intel

    @classmethod
    def _parse_manifest(
        cls,
        path: str,
        text: str,
        frameworks: List[FrameworkDetection],
        dependencies: List[str],
        languages: Set[str],
    ):
        """Parse dependency manifests and extract frameworks."""
        if "package.json" in path:
            languages.add("TypeScript/JavaScript")
            try:
                data = json.loads(text)
                all_deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                for dep in all_deps:
                    dependencies.append(dep)
                    for fw, cat, _ in cls.FRAMEWORK_SIGNATURES:
                        if dep.lower() == fw:
                            frameworks.append(FrameworkDetection(name=fw, category=cat, version=all_deps[dep], manifest_source=path))
            except Exception:  # noqa: S110
                pass

        elif "pyproject.toml" in path or "requirements.txt" in path:
            languages.add("Python")
            found_pkgs = re.findall(r"['\"]?([a-zA-Z0-9_\-]+)(?:>=|<=|==|~=|>|<|\[|;|\"|'|\s|$)", text)
            for pkg in found_pkgs:
                pkg_clean = pkg.lower().strip()
                if pkg_clean in {"project", "dependencies", "optional", "build", "system", "tool", "name", "version", "description", "true", "false", "requires"}:
                    continue
                dependencies.append(pkg_clean)
                for fw, cat, _ in cls.FRAMEWORK_SIGNATURES:
                    if pkg_clean == fw and not any(f.name == fw for f in frameworks):
                        frameworks.append(FrameworkDetection(name=fw, category=cat, manifest_source=path))

    @classmethod
    def _extract_python_symbols(cls, fpath: str, code: str, symbols: List[RelatedSymbol]):
        """Extract top-level functions and classes using Python AST without executing code."""
        try:
            tree = ast.parse(code)
            for node in tree.body:
                if isinstance(node, ast.FunctionDef):
                    args = [a.arg for a in node.args.args]
                    symbols.append(
                        RelatedSymbol(
                            file_path=fpath,
                            symbol_name=node.name,
                            symbol_type="function",
                            signature=f"def {node.name}({', '.join(args)})",
                        )
                    )
                elif isinstance(node, ast.ClassDef):
                    symbols.append(
                        RelatedSymbol(
                            file_path=fpath,
                            symbol_name=node.name,
                            symbol_type="class",
                            signature=f"class {node.name}",
                        )
                    )
        except Exception:  # noqa: S110
            pass

    @classmethod
    def _extract_js_symbols(cls, fpath: str, code: str, symbols: List[RelatedSymbol]):
        """Extract JS/TS function and class declarations via regex without execution."""
        fn_matches = re.findall(r"(?:export\s+)?(?:function\s+([a-zA-Z0-9_]+)|const\s+([a-zA-Z0-9_]+)\s*=\s*(?:\([^)]*\)|[a-zA-Z0-9_]+)\s*=>)", code)
        for m in fn_matches[:3]:
            name = m[0] or m[1]
            if name:
                symbols.append(
                    RelatedSymbol(
                        file_path=fpath,
                        symbol_name=name,
                        symbol_type="function",
                        signature=f"function {name}()",
                    )
                )
