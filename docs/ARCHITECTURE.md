# REVORA — System Architecture & Design Specification

## 1. System Vision & Objective

REVORA is an automated, continuous code review and security intelligence platform designed specifically for GitHub Pull Requests. Its primary objective is to eliminate boilerplate PR review overhead while catching critical vulnerabilities, performance regressions, and architectural bugs before merging.

---

## 2. Architecture Overview

<div align="center">

![REVORA Architecture & Review Workflow](../assets/architecture-workflow.jpg)

</div>

```
                                      +------------------------+
                                      |     GitHub Platform    |
                                      | Webhooks | REST API v3 |
                                      +------------+-----------+
                                                   |
                             Webhook Event (HMAC)  | REST Fetch / Post Comments
                                                   v
+---------------------------------------------------------------------------------------------------+
| REVORA Backend Core                                                                               |
|                                                                                                   |
|  +---------------------+        +--------------------+        +-------------------------------+  |
|  | Webhook Ingestion   | -----> | Event Validator &  | -----> | Review Job Scheduler          |  |
|  | Endpoint (HMAC SHA) |        | Deduplication Unit |        | (Async Background Tasks)       |  |
|  +---------------------+        +--------------------+        +---------------+---------------+  |
|                                                                               |                   |
|                                                                               v                   |
|  +----------------------------------------------------------------------------+----------------+  |
|  | Review Engine                                                                               |  |
|  |                                                                                             |  |
|  |  +------------------+     +-----------------------+     +--------------------------------+  |  |
|  |  | Unified Diff     | --> | Deterministic Static  | --> | LLM Intelligence Engine        |  |  |
|  |  | Chunker & Parser |     | & Heuristic Scanners  |     | (Structured Prompt & Guardrail)|  |  |
|  |  +------------------+     +-----------------------+     +----------------+---------------+  |  |
|  |                                                                          |                  |  |
|  |                                                                          v                  |  |
|  |                                                   +--------------------------------------+  |  |
|  |                                                   | Finding Aggregator & Deduplication   |  |  |
|  |                                                   | & Confidence Scorer                  |  |  |
|  |                                                   +----------------------+---------------+  |  |
|  +--------------------------------------------------------------------------|------------------+  |
|                                                                             v                     |
|  +-------------------------+                                 +---------------------------------+  |
|  | PostgreSQL Persistence  | <============================== | GitHub Comment Publishing &     |  |
|  | (Async SQLAlchemy)      |                                 | Status Check Reporter           |  |
|  +------------+------------+                                 +---------------------------------+  |
+---------------|-----------------------------------------------------------------------------------+
                |
                v REST API (FastAPI v1)
+---------------------------------------------------------------------------------------------------+
| REVORA Developer Web Console (React + TypeScript + Tailwind CSS)                                 |
| - Repository Inventory & Settings                                                                 |
| - PR Review Dashboard & Detailed Findings Inspector                                               |
| - Interactive Line-by-Line Diff & Remediation Suggester                                           |
+---------------------------------------------------------------------------------------------------+
```

---

## 3. Data Model Design

The core relational database schema consists of:

1. **`repositories`**:
   - `id`: UUID (Primary Key)
   - `github_repo_id`: BigInteger (Unique, indexed)
   - `owner`: String (e.g. `octocat`)
   - `name`: String (e.g. `hello-world`)
   - `full_name`: String (e.g. `octocat/hello-world`)
   - `installation_id`: BigInteger
   - `is_active`: Boolean
   - `default_branch`: String
   - `settings`: JSONB (custom thresholds, rules enabled)
   - `created_at`, `updated_at`: DateTime (UTC)

2. **`pull_requests`**:
   - `id`: UUID (Primary Key)
   - `repository_id`: UUID (Foreign Key -> repositories.id)
   - `github_pr_number`: Integer
   - `title`: String
   - `author`: String
   - `state`: Enum (`OPEN`, `CLOSED`, `MERGED`)
   - `head_sha`: String (40-char hash)
   - `base_sha`: String (40-char hash)
   - `head_branch`: String
   - `base_branch`: String
   - `diff_stats`: JSONB (additions, deletions, changed_files)
   - `created_at`, `updated_at`: DateTime (UTC)

3. **`review_runs`**:
   - `id`: UUID (Primary Key)
   - `pull_request_id`: UUID (Foreign Key -> pull_requests.id)
   - `commit_sha`: String
   - `status`: Enum (`PENDING`, `IN_PROGRESS`, `COMPLETED`, `FAILED`)
   - `summary`: Text
   - `findings_count`: Integer (default 0)
   - `critical_count`: Integer (default 0)
   - `high_count`: Integer (default 0)
   - `execution_duration_ms`: Integer
   - `error_message`: Text (nullable)
   - `created_at`, `completed_at`: DateTime (UTC)

4. **`findings`**:
   - `id`: UUID (Primary Key)
   - `review_run_id`: UUID (Foreign Key -> review_runs.id)
   - `category`: Enum (`SECURITY`, `BUG`, `PERFORMANCE`, `CODE_SMELL`, `STYLE`)
   - `severity`: Enum (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`)
   - `title`: String (concise headline)
   - `description`: Text (detailed explanation)
   - `file_path`: String
   - `line_start`: Integer
   - `line_end`: Integer
   - `suggested_patch`: Text (nullable diff or code replacement)
   - `confidence_score`: Float (0.0 to 1.0)
   - `evidence`: Text (reproduction or logic explanation)
   - `is_published_to_github`: Boolean (default false)
   - `github_comment_id`: BigInteger (nullable)
   - `created_at`: DateTime (UTC)

5. **`webhook_events`**:
   - `id`: UUID (Primary Key)
   - `event_type`: String (e.g. `pull_request.opened`, `pull_request.synchronize`)
   - `delivery_id`: String (Unique, from `X-GitHub-Delivery`)
   - `payload`: JSONB
   - `processed`: Boolean (default false)
   - `error`: Text (nullable)
   - `created_at`: DateTime (UTC)

---

## 4. Review Engine Pipeline

The review engine operates through a formal 12-stage analysis pipeline:
1. **Retrieve PR Diff**: Retrieves raw unified diff from GitHub integration service or direct API input.
2. **Parse Modified Files**: `DiffParser` breaks unified diffs into file chunks, parsing hunk headers and exact line additions/deletions.
3. **Identify Programming Languages**: Detects target languages (`.py`, `.ts`, `.tsx`, `.js`, `.go`, `.rs`, `.sql`, etc.).
4. **Extract Changed Functions & Context**: Maps added/modified lines (`all_changed_lines`) and hunk headers.
5. **Build Bounded Context**: Filters lockfiles, generated assets, and minified bundles; applies token boundaries.
6. **Deterministic Static Analysis**: `HeuristicScanner` evaluates deterministic regex/AST rules for secrets, SQL injection, `eval`, `shell=True`, pickle deserialization, and timing attack comparisons.
7. **Execute AI Review Categories**: `ReviewOrchestrator` coordinates specialized review modules (`BugReviewAgent`, `SecurityReviewAgent`, `PerformanceReviewAgent`, `QualityReviewAgent`).
8. **Parse Structured AI Responses**: Strictly validates JSON outputs against Pydantic `EngineFinding` schemas.
9. **Validate Findings**: Reconciles finding line references against changed lines (`FindingValidator.validate_line_references`). Untouched lines are rejected to avoid flagging pre-existing debt.
10. **Deduplicate Findings**: Clustered fingerprinting removes overlaps between static analysis and LLM models.
11. **Calculate Review Summary**: Computes severity distribution (`critical`, `high`, `medium`, `low`, `info`), overall conclusion (`approved`, `changes_requested`, `comment`), and markdown summary.
12. **Database Persistence**: Writes `Review` and `ReviewFinding` entities to PostgreSQL with execution duration telemetry.

### Multi-Provider Architecture
- **Google Gemini API**: Native JSON response schema mode (`gemini-1.5-pro`).
- **OpenAI API**: Chat completions endpoint with strict `json_object` format (`gpt-4o-mini`, `gpt-4o`).
- **Ollama Local Models**: Privacy-first on-premise review via `/api/chat` with JSON formatting (`llama3`, `codellama`).
- **Mock AI Provider**: Deterministic offline provider for zero-cost automated CI testing.
All models are dynamically configured via environment variables and settings without hardcoded dependencies.
