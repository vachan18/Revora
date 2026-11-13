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

The review engine operates in 4 staged gates:
1. **Diff Parsing & Boundary Resolution**:
   - Ingests raw unified diffs from GitHub.
   - Extracts modified hunks, file paths, new vs old line mappings.
   - Discards generated files, lockfiles, binaries, and vendored code (`package-lock.json`, `pnpm-lock.yaml`, `min.js`, etc.).
2. **Deterministic Heuristic & Security Scanner**:
   - High-confidence regex / AST checks for secret exposure (AWS keys, GitHub tokens, private keys).
   - Known dangerous calls (`eval()`, SQL string concatenations, command injection risks).
   - Zero hallucination guarantee on static matches.
3. **LLM Cognitive Analysis**:
   - Feeds sanitized hunk context, PR title, description, and modified scope to structured prompt.
   - Outputs strict JSON matching the `Finding` schema.
   - Post-processes and validates confidence score, line number validity against actual diff hunks.
4. **Publishing & Deduplication Gate**:
   - Filters findings below the configurable confidence threshold (default >= 0.75).
   - Deduplicates identical findings across consecutive commits on the same PR.
   - Publishes review summary and inline comments via GitHub Pull Request Review API.
