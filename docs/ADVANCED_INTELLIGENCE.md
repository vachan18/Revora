# REVORA Advanced Intelligence Architecture & Specification

## Overview

Phase 7 expands REVORA from an automated static and AI-assisted PR reviewer into a complete developer intelligence and review copilot platform.

The core design tenets of Phase 7:
1. **Consensus without Blind Trust:** Multi-model reviews aggregate independent opinions across AI providers (OpenAI, Gemini, Anthropic, DeepSeek, Local LLMs), tracking consensus and divergence. *Model agreement is never interpreted as proof of correctness.*
2. **Bounded Repository Context:** Never send unbounded code or entire repositories to an LLM. Bounded context retrieval reads package manifests, AST top-level symbols, directory topology, and tool configurations within a strict token budget (< 4,000 characters).
3. **Mandatory Human-in-the-Loop for Code Mutation:** AI-generated fix proposals (unified git diffs, side-effect warnings) and test suites cannot be applied or merged without explicit human approval (enforced with HTTP 403 authorization gates).
4. **Governed Extensibility via MCP:** Model Context Protocol (JSON-RPC 2.0) exposes REVORA review and context capabilities to external AI clients with bearer authentication, fine-grained permission scopes, and structured audit logs.
5. **Empirical Developer Intelligence:** Metrics (false-positive rates, model accuracy, turnaround latency, hotspots) are calculated *strictly* from user-labeled outcomes (`confirmed` vs `dismissed_false_positive`). Synthetic or guessed accuracy metrics are strictly forbidden.

---

## 1. Multi-Model Review & Consensus Intelligence (`Phase 7.1`)

### Architecture
- **Location:** `backend/app/review_engine/multi_model/`
- **Engine:** `MultiModelReviewEngine` and `ConsensusEngine`
- Concurrently queries multiple registered LLM review engines (`gpt-4o`, `gemini-1.5-pro`, `claude-3-5-sonnet`, etc.).
- Compares findings across models using normalized location matching (file path, line start ± 2 lines) and semantic category clustering.
- Calculates consensus metrics:
  - `model_agreements`: Map of finding IDs to lists of agreeing models.
  - `consensus_rate`: Proportion of findings supported by $\ge 2$ models.
  - `divergent_findings_count`: Findings flagged by only a single model.
- **Strict Guardrail:** Every multi-model consolidated report embeds the statutory disclaimer:
  > *"Model agreement does not constitute proof of correctness. Disagreements highlight areas requiring prioritized human review."*

---

## 2. Bounded Repository Context & Codebase Intelligence (`Phase 7.2`)

### Architecture
- **Location:** `backend/app/review_engine/repo_intelligence/`
- **Engine:** `RepoIntelligenceAnalyzer`
- **Context Extraction:**
  - **Manifest Discovery:** Inspects `pyproject.toml`, `requirements.txt`, `package.json`, `Cargo.toml`, `go.mod` to infer programming languages, frameworks (FastAPI, React, Django, Next.js), and key dependencies.
  - **Linter & Style Conventions:** Discovers project config files (`ruff.toml`, `.eslintrc`, `tsconfig.json`, `pytest.ini`, `.prettierrc`).
  - **AST Symbol Indexing:** Uses Python AST parsing and regex heuristics to extract top-level exported functions, classes, and signatures across modified and neighboring files.
- **Budgeting:** Enforces a maximum character budget (default: 4,000 characters) to prevent context flooding and control token costs.

---

## 3. AI Fix Suggestions & Patch Proposal Engine (`Phase 7.3`)

### Architecture
- **Location:** `backend/app/review_engine/fix_suggestions/`, `backend/app/services/fix_proposal_service.py`, `backend/app/api/v1/fix_proposals.py`
- **Database Model:** `FixProposal` (`fix_proposals` table)
- **Features:**
  - Unified git diff generation (`diff_patch`) for review findings.
  - Before-and-after code snippet extraction.
  - Plain-English explanation of why the fix resolves the vulnerability or code smell.
  - Potential side-effects breakdown (breaking API changes, performance impacts, concurrent state mutations).
- **Security & Authorization Gate:**
  - Status progression: `pending` $\rightarrow$ `approved` / `rejected` $\rightarrow$ `applied`.
  - The `apply_fix_proposal` service explicitly blocks execution and returns HTTP 403 if `status != 'approved'`.
  - Fixes cannot be applied automatically without human review notes and signature.

---

## 4. AI Test Generation Engine with Review Workflow (`Phase 7.4`)

### Architecture
- **Location:** `backend/app/review_engine/test_generator/`, `backend/app/services/test_suggestion_service.py`, `backend/app/api/v1/test_suggestions.py`
- **Database Model:** `TestSuggestion` (`test_suggestions` table)
- **Features:**
  - Generates ready-to-execute test suites for modified functions across Pytest, Vitest, and Jest.
  - Generates dedicated test cases for:
    - **Happy Path:** Expected behaviors and standard parameter ranges.
    - **Edge Cases:** Boundary conditions, zero values, empty collections, null inputs.
    - **Error Handling:** Anticipated exceptions, HTTP 4xx/5xx responses, malformed payloads.
    - **Security Assertions:** Injection attempts, unauthorized access bypasses, resource limits.
  - Human review workflow: Developers can inspect, accept, or reject generated tests via REST API endpoints (`POST /api/v1/test-suggestions/{id}/review`).

---

## 5. Granular Review Configuration (`Phase 7.5`)

### Architecture
- **Location:** `backend/app/models/review_configuration.py`, `backend/app/services/settings_service.py`, `backend/app/services/github_review_publisher.py`
- Repository owners configure review policies per repository:
  - `enabled_categories`: Selective filtering (e.g., `["security", "bug", "code_quality", "performance"]`).
  - `min_severity`: Threshold enforcement (`info`, `low`, `medium`, `high`, `critical`).
  - `excluded_paths`: Glob pattern exclusions (e.g., `["tests/*", "migrations/*", "vendor/**", "*.min.js"]`).
  - `language_rules`: Language-specific rule sets (e.g., `{"python": {"ban_eval": True}, "typescript": {"strict_null": True}}`).
  - `ai_providers`: Allowed model providers for multi-model consensus.
  - `strictness_level`:
    - `permissive`: Low false-positive tolerance, flags only high-confidence critical flaws.
    - `standard`: Balanced detection (confidence $\ge 0.70$).
    - `strict`: Exhaustive detection including style warnings (confidence $\ge 0.50$).

---

## 6. Model Context Protocol (MCP) Server (`Phase 7.6`)

### Architecture
- **Location:** `backend/app/mcp/server.py`, `backend/app/mcp/schemas.py`, `backend/app/api/v1/mcp.py`
- **Database Model:** `McpAuditLog` (`mcp_audit_logs` table)
- Exposes standard Model Context Protocol (JSON-RPC 2.0) interface:
  - `tools/list`: Lists available tools, parameter schemas, and descriptions.
  - `tools/call`: Executes authorized tools with argument validation.
- **Available MCP Tools:**
  1. `review_diff`: Triggers automated code analysis on a git diff.
  2. `get_repository_context`: Retrieves bounded repository metadata, conventions, and AST symbols from the manifests and files the client sends in `file_contents` (keyed by repository-relative path). The server's own filesystem is never read.
  3. `generate_fix_proposal`: Generates a unified diff patch and side-effects explanation for a finding.
  4. `generate_tests`: Generates targeted test suites for modified code.
  5. `get_security_findings`: Queries security findings for a repository in the caller's organization (another organization's repository returns no findings).
- **Security & Auditability:**
  - Authentication: a REVORA access token, sent as `Authorization: Bearer <token>` or `X-API-Key: <token>`. Missing, invalid, expired or refresh tokens get `401`; a user without an organization gets `403`.
  - Scopes come from the caller's role: `viewer` → `reviews:read`; `member` → `reviews:read`, `fixes:propose`, `tests:generate`; `admin` → those plus `reviews:write`.
  - Tools run inside the caller's organization, and AI spend from MCP calls is attributed to it.
  - Every MCP RPC invocation writes an immutable record to `mcp_audit_logs` with caller identity, tool name, execution status, and duration.

---

## 7. Developer Intelligence & Labeled Analytics (`Phase 7.7`)

### Architecture
- **Location:** `backend/app/services/analytics_service.py`, `backend/app/schemas/developer_intelligence.py`, `backend/app/api/v1/analytics.py`
- **Endpoint:** `GET /api/v1/analytics/repositories/{id}/developer-intelligence`
- **Empirical Tracking:**
  - **Hotspot Files:** Ranked list of files with highest density of bugs, security findings, and total issues.
  - **Recurring Code Issues:** Frequency distribution of rule IDs, CWEs, and bug categories across reviews.
  - **Turnaround Latency:** Average review execution time calculated from real `reviews.duration_ms`.
  - **Empirical Accuracy & False-Positive Rates:**
    $$\text{False Positive Rate} = \frac{\text{Dismissed Findings}}{\text{Confirmed Findings} + \text{Dismissed Findings}}$$
    $$\text{Accuracy} = \frac{\text{Confirmed Findings}}{\text{Confirmed Findings} + \text{Dismissed Findings}}$$
  - **Strict No-Hallucination Policy:** If zero labeled outcomes exist for a repository or model, metrics return `null` (`None`). Accuracy is never synthesized or assumed without developer confirmation or dismissal actions.
