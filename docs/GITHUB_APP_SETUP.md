# REVORA GitHub App Integration & Setup Guide

REVORA uses a dedicated **GitHub App** architecture for enterprise-grade security, multi-tenant isolation, and automated webhook lifecycle management. Personal Access Tokens (PATs) are explicitly **not** used as the primary authentication mechanism because GitHub Apps provide fine-grained permissions, short-lived tokens (60 minutes), and organization-level installation boundaries.

---

## 1. Architecture Overview

```
                      ┌────────────────────────────────────────┐
                      │              GitHub.com                │
                      │  (Events, Webhooks, Repos, Diff, PRs)  │
                      └──────────────────┬─────────────────────┘
                                         │
             1. Webhook (HMAC-SHA256)   │  2. Short-Lived Installation Token
             X-Hub-Signature-256        │     (RS256 JWT via Private Key)
                                         ▼
                      ┌────────────────────────────────────────┐
                      │             REVORA Backend             │
                      │   - Webhook Ingestion Service          │
                      │   - Idempotency via WebhookDelivery    │
                      │   - Integration Service (Sync & Diff)  │
                      └──────────────────┬─────────────────────┘
                                         │
                                         ▼
                      ┌────────────────────────────────────────┐
                      │            PostgreSQL / Redis          │
                      │   - Installations & Repositories       │
                      │   - Pull Requests & Review Jobs        │
                      └────────────────────────────────────────┘
```

---

## 2. GitHub App Creation Steps

### Step 2.1: Register the GitHub App
1. Go to your GitHub account or Organization settings:
   - **User Settings**: `Settings` -> `Developer Settings` -> `GitHub Apps` -> `New GitHub App`.
   - **Organization Settings**: `Organization Settings` -> `Developer Settings` -> `GitHub Apps` -> `New GitHub App`.
2. Fill in the general information:
   - **GitHub App name**: `REVORA Code Review` (or unique variant)
   - **Homepage URL**: `https://revora.ai` (or your staging domain)
   - **Callback URL**: `https://api.revora.ai/api/v1/integrations/github/callback` (or `http://localhost:8000/api/v1/integrations/github/callback`)
   - **Setup URL (optional)**: `http://localhost:5173/repositories` (redirects user to Repository Management after installation)
   - **Webhook URL**: `https://api.revora.ai/api/v1/webhooks/github` (or your public tunneling URL, e.g., ngrok)
   - **Webhook secret**: Generate a secure 32+ character random secret (e.g., `openssl rand -hex 32`) and save it.

### Step 2.2: Generate Private Key
1. In the GitHub App settings page, scroll down to the **Private keys** section.
2. Click **Generate a private key**.
3. A `.pem` file will be downloaded (e.g. `revora-app.2026-11-13.private-key.pem`).
4. Securely store this private key. In REVORA, you can provide it via `GITHUB_APP_PRIVATE_KEY` (string or base64) or `GITHUB_APP_PRIVATE_KEY_PATH` (file path).

---

## 3. Required Permissions

REVORA enforces the principle of **least privilege**. Only the minimum necessary permissions are requested:

### Repository Permissions
| Permission | Access | Purpose in REVORA |
| :--- | :--- | :--- |
| **Pull Requests** | `Read and write` | Retrieve PR metadata, diffs, changed files, and post automated AI review comments. |
| **Contents** | `Read-only` | Fetch repository source files, configurations (`revora.yml`), and branch references. |
| **Metadata** | `Read-only` | Access basic repository info (mandatory default for all GitHub Apps). |
| **Commit Statuses** | `Read and write` | Publish commit build and verification status checks on PRs. |
| **Checks** | `Read and write` | Create detailed GitHub Check Runs displaying review findings with line-level annotations. |

### Organization Permissions
| Permission | Access | Purpose in REVORA |
| :--- | :--- | :--- |
| **Members** | `Read-only` | Verify repository permissions, roles, and contributor team memberships. |

---

## 4. Required Webhook Events

Subscribe to the following events under **Subscribe to events**:

- [x] **Pull request**:
  - `pull_request.opened`: Triggers initial automated review and creates PR record.
  - `pull_request.synchronize`: Triggers re-review when new commits are pushed.
  - `pull_request.reopened`: Resumes review monitoring.
  - `pull_request.closed`: Updates PR state to `closed` or `merged`.
- [x] **Installation**:
  - `installation.created`: Registers GitHub installation and provisions organization workspace.
  - `installation.deleted`: Revokes access and deactivates linked repositories.
  - `installation.suspend`: Temporarily halts automated reviews.
  - `installation.unsuspend`: Restores review capability.
- [x] **Installation target**:
  - Tracks repository additions and removals under the installation.

---

## 5. Environment Configuration

Add the following variables to your `.env` file in `backend/`:

```env
# GitHub App Configuration
GITHUB_APP_ID=123456
GITHUB_CLIENT_ID=Iv1.xxxxxxxxxxxx
GITHUB_CLIENT_SECRET=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
GITHUB_WEBHOOK_SECRET=your_super_secret_webhook_hmac_key_32chars
GITHUB_APP_PRIVATE_KEY_PATH=/path/to/github-app-private-key.pem

# Alternatively, pass the raw PEM content directly (useful in cloud/container environments):
# GITHUB_APP_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\n...\n-----END RSA PRIVATE KEY-----"
```

---

## 6. Security & Idempotency Safeguards

1. **HMAC-SHA256 Signature Verification**:
   - All inbound webhooks to `/api/v1/webhooks/github` are verified using `X-Hub-Signature-256`. Webhooks with missing or mismatching signatures are rejected immediately with HTTP 401 Unauthorized.
2. **Delivery Deduplication**:
   - The unique `X-GitHub-Delivery` GUID header is recorded in the `webhook_deliveries` table.
   - Any duplicate delivery is identified and safely ignored without double-processing.
3. **Short-Lived Installation Access Tokens**:
   - Installation access tokens have an expiry of 60 minutes. REVORA dynamically mints tokens using RS256 JWTs and caches them for 50 minutes.
4. **Never Expose Private Keys**:
   - Private keys and client secrets are stored exclusively in backend memory and never passed to frontend clients or logs.
