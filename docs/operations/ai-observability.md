# AI Provider Cost, Latency & Quality Observability

Issue #117. REVORA records every AI provider call so operators and org admins can see what AI costs, how fast and reliable each provider is, and whether a model's findings are any good. It also warns admins before spend gets out of hand.

## 1. What is recorded

Each provider attempt writes one row to `ai_call_events`. That includes failed attempts, providers the failover router skipped, and reused (cached) work.

| Field | Meaning |
|---|---|
| `operation` | `review`, `fix_suggestion`, `test_generation`, `health_check`, `benchmark`, `analyze_diff`, `mcp` |
| `provider`, `model` | Provider and model that served (or was skipped for) the call |
| `organization_id`, `review_id`, `repository_id`, `review_job_id`, `job_attempt`, `benchmark_run_id` | Correlation |
| `failover_chain_id`, `failover_position`, `is_fallback` | Position within one failover chain; `is_fallback` means a provider other than the first served it |
| `outcome` | `success`, `error`, `skipped_circuit_open`, `skipped_unconfigured`, `cache_hit` |
| `error_category`, `http_status` | `timeout`, `rate_limited`, `auth`, `client_error`, `server_error`, `connection`, `provider_error`, `other` |
| `input_tokens`, `output_tokens` | As reported by the provider. `NULL` when the provider reports no usage, never guessed. |
| `cost_usd`, `pricing_status`, `pricing_version` | Estimated cost (see §2) |
| `latency_ms` | Wall-clock time of the provider call |

Review findings also store `ai_provider` / `ai_model`, so production quality can be attributed to a model.

### What is never recorded

There are no free-text columns. Prompts, model responses and provider error messages are **never** stored or logged. An error is reduced to its category and HTTP status. Provider error bodies are scrubbed and truncated before logging, and are never put into exception text. The Gemini key is sent in the `x-goog-api-key` header, not the URL. API responses and `/metrics` expose only these categorised fields. The test `test_usage_api_and_metrics_never_expose_prompts_or_secrets` enforces this end to end.

## 2. Cost estimates

Costs are **estimates from public list prices**, not invoices. Prices live in `backend/app/review_engine/pricing.py`, versioned by `PRICING_VERSION`. They are matched by provider plus the longest model-name prefix, so dated snapshots resolve to their model family.

| `pricing_status` | `cost_usd` | Meaning |
|---|---|---|
| `priced` | number | Price known and the provider reported usage |
| `free` | `0` | Self-hosted or offline provider (`ollama`, `mock`), or reused work |
| `unpriced` | `NULL` | No price known for this model |
| `no_usage` | `NULL` | Price known, but the provider returned no token usage |

Unknown cost is **never counted as $0**. APIs return `cost_usd: null` and an `unpriced_calls` count, and the UI shows "—". Tiered prices (long-context tiers, batch, cache reads) are not modelled; the base tier is used.

### Overriding prices without a deploy

`AI_MODEL_PRICING_JSON` adds or corrects prices, in USD per million tokens:

```bash
AI_MODEL_PRICING_JSON='{"anthropic": {"claude-opus-5-5": {"input": 4, "output": 20}}, "custom": {"my-model": {"input": 0.5, "output": 1.5}}}'
```

The value is validated at startup. Malformed JSON, a non-numeric price or a negative price stops the process with a clear error rather than mis-costing every call.

## 3. Querying usage

All endpoints are under `/api/v1`. The organization endpoints are **admin only** and scoped to the caller's organization. The look-back window `days` is 1–90 (default 30).

| Endpoint | Returns |
|---|---|
| `GET /ai-usage/summary?days=` | Totals (calls, tokens, cost, unpriced calls, error rate, fallback rate, p50/p95/avg latency, skipped, reused), plus breakdowns by provider/model, by operation and per day |
| `GET /ai-usage/reviews?days=&limit=` | Most expensive reviews (limit ≤ 50) with PR and repository |
| `GET /ai-usage/models?days=` | Per provider/model: production finding triage (confirmed vs dismissed as false positive), review cost per review, p95 latency, and the latest benchmark run |
| `GET /ai-usage/budget` / `PUT /ai-usage/budget` | Budget and month-to-date status (see §4) |
| `GET /reviews/{id}/ai-usage` | Every AI attempt for one review. Visible to anyone with access to the repository; another organization gets 403. |

Definitions: `calls` counts real provider attempts (`success` + `error`). `error_rate` = failed / calls. `fallback_rate` = successful calls served by a fallback provider / successful calls. Latency percentiles use the most recent 10,000 calls.

The UI shows the same data at **AI Usage** (`/ai-usage`, admin only), in the **AI cost & latency** panel on each pull request, and in the budget card under **AI Settings**.

## 4. Budgets and alerts

Each organization can set one **monthly** budget. The month is the UTC calendar month.

| Field | Rule |
|---|---|
| `monthly_budget_usd` | > 0, at most 1,000,000, at most 2 decimals |
| `warning_threshold_pct` | 1–100 (default 80) |
| `critical_threshold_pct` | greater than the warning threshold, at most 200 (default 100) |
| `enabled` | when false, no alerts are sent |

Budgets are **alert-only: they never block or degrade reviews.**

- **When it is checked.** Right after any AI calls that cost money are persisted, and right after an admin saves the budget, so lowering it below current spend alerts immediately. A failing check is logged (`ai_budget_check_failed`) and never fails the review.
- **Who is alerted.** Every active admin of the organization gets an in-app notification:
  - event type `ai.budget_warning` (severity `warning`) or `ai.budget_exceeded` (severity `critical`)
  - category `ai`
  - links to `/ai-usage`
- **How often.** Exactly once per level per month. The idempotency key `ai_budget:{org}:{YYYY-MM}:{level}` guarantees this even when several workers cross the threshold at the same moment. A new month starts fresh.
- **Preferences.** Warning alerts follow each admin's *AI failures* notification preference. Critical alerts are never suppressed.
- **Logging.** A structured `ai_budget_threshold_crossed` warning is logged with organization id, level, utilization, threshold, unpriced call count and recipient count.
- **Unpriced calls.** Spend counts priced calls only. When unpriced calls exist, the alert and the UI say how many were not counted.

Budget changes are written to the audit log as `AI_BUDGET_UPDATED`.

## 5. Metrics (`GET /metrics`)

These are computed from `ai_call_events` at scrape time over a rolling 24h window, the same way and behind the same `METRICS_TOKEN` gate as the queue metrics in [Durable Review Jobs](durable-review-jobs.md). Labels never contain organization, review or repository ids. Label values are escaped, and at most 20 provider/model series are emitted; the rest are reported as `model="other"`.

| Metric | Type | Labels |
|---|---|---|
| `revora_ai_calls_24h` | gauge | `provider`, `model`, `outcome` |
| `revora_ai_cost_usd_24h` | gauge | `provider`, `model` (priced calls only) |
| `revora_ai_unpriced_calls_24h` | gauge | none |
| `revora_ai_fallback_calls_24h` | gauge | none |
| `revora_ai_call_latency_seconds` | histogram | `provider` |
| `revora_ai_budget_orgs` | gauge | `level` = `ok` / `warning` / `critical` (enabled budgets, month to date) |

### Example alert rules

```yaml
groups:
  - name: revora-ai
    rules:
      - alert: RevoraAIBudgetCritical
        expr: revora_ai_budget_orgs{level="critical"} > 0
        for: 15m
        labels: { severity: warning }
        annotations:
          summary: "{{ $value }} organization(s) are over their monthly AI budget"
      - alert: RevoraAIHighErrorRate
        expr: |
          sum by (provider) (revora_ai_calls_24h{outcome="error"})
            / clamp_min(sum by (provider) (revora_ai_calls_24h{outcome=~"success|error"}), 1) > 0.10
          and sum by (provider) (revora_ai_calls_24h{outcome=~"success|error"}) > 20
        for: 30m
        labels: { severity: warning }
      - alert: RevoraAIHighFallbackRate
        expr: |
          revora_ai_fallback_calls_24h
            / clamp_min(sum(revora_ai_calls_24h{outcome="success"}), 1) > 0.25
        for: 30m
        labels: { severity: warning }
      - alert: RevoraAILatencyP95High
        expr: |
          histogram_quantile(0.95, sum by (provider, le) (revora_ai_call_latency_seconds_bucket)) > 30
        for: 30m
        labels: { severity: warning }
      - alert: RevoraAIUnpricedCalls
        expr: revora_ai_unpriced_calls_24h > 0
        for: 1h
        labels: { severity: info }
        annotations:
          summary: "AI calls to models without a price; add them to AI_MODEL_PRICING_JSON"
```

Because these series are 24h-window gauges, not counters, use them directly; don't apply `rate()`.

## 6. Benchmark quality

The evaluation harness scores a provider/model on the built-in, versioned dataset (`DATASET_VERSION` in `backend/app/review_engine/evaluation/dataset.py`). With `--persist`, the run and its AI calls are stored, and `GET /ai-usage/models` shows the latest run next to production quality:

```bash
cd backend
DATABASE_URL=... GIT_SHA=$(git rev-parse HEAD) \
  uv run python -m app.review_engine.evaluation.runner --provider anthropic --model claude-sonnet-4-5 --mode ai --persist
```

- `--provider` selects exactly that provider; an unknown name fails. `--model` overrides its configured model.
- Without `--persist` the database is not touched, and the JSON/Markdown reports and exit code behave as before.
- Benchmark rows are global (built-in dataset, no tenant data). Compare them like for like: same `dataset_version` and `mode`.
- Production quality is the share of a model's findings that reviewers dismissed as false positives versus confirmed. It is only meaningful once findings have been triaged.

## 7. Schema and rollout

Migration `0010_ai_observability` is purely additive: three new tables and two nullable `review_findings` columns. The previous release keeps working against the upgraded schema, and `alembic downgrade -1` drops them cleanly. Run `alembic upgrade head` before deploying the new API and workers. No backfill is needed: usage is recorded from deployment onward.

`ai_call_events` grows by one row per provider attempt. Retention is not automated yet; prune old rows by `created_at` if needed. Budgets only read the current month, and dashboards read at most 90 days.
