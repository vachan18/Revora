# Zero-Downtime Fernet Key Rotation Protocol

## 1. Overview & Security Architecture

REVORA stores third-party AI provider API credentials (OpenAI, Gemini, Anthropic) and external access tokens encrypted at rest in PostgreSQL using AES-128-CBC encryption in authenticated Fernet tokens.

All encrypted columns utilize the custom SQLAlchemy type `EncryptedString` (`app.core.types.EncryptedString`), ensuring that plain-text secrets are never written to disk, database pages, or database backups.

When `ENCRYPTION_KEY` must be rotated (e.g. during scheduled 90-day cryptographic hygiene or incident response), the key rotation utility `app.core.key_rotation` guarantees:
1. Zero-downtime execution.
2. Complete transactional atomicity (atomic PostgreSQL transaction).
3. Immediate automatic rollback if any record fails decryption.
4. Comprehensive audit logging without leaking secret values.

---

## 2. Key Generation

Generate a cryptographically secure 32-byte key:

```bash
python -c "import secrets, base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Output format example:
```
EXAMPLE_BASE64_32BYTE_KEY_FOR_DOCS_ONLY=
```

---

## 3. Pre-Flight Verification & Dry Run

Before updating application runtime configurations, run a dry-run check against the database:

```bash
cd backend
python -m app.core.key_rotation \
  --old-key "$CURRENT_ENCRYPTION_KEY" \
  --new-key "$NEW_ENCRYPTION_KEY" \
  --dry-run
```

Expected output:
```
[INFO] [DRY RUN] Verified rotation for 14/14 records.
SUCCESS: Processed 14 records, rotated 14 secrets.
```

If the dry run reports any decryption error, the command terminates with exit code 1 and no changes are made.

---

## 4. Live Key Rotation Execution

Execute the atomic rotation inside a single database transaction:

```bash
cd backend
python -m app.core.key_rotation \
  --old-key "$CURRENT_ENCRYPTION_KEY" \
  --new-key "$NEW_ENCRYPTION_KEY"
```

Expected output:
```
[INFO] Key rotation successful: 14 records re-encrypted and committed.
SUCCESS: Processed 14 records, rotated 14 secrets.
```

---

## 5. Deployment & Configuration Rollout

1. Update the environment secret `ENCRYPTION_KEY` in your secret manager (AWS Secrets Manager, HashiCorp Vault, or GitHub Secrets):
   ```
   ENCRYPTION_KEY="<NEW_KEY>"
   ```
2. Trigger a rolling restart of backend API workers and background Celery containers:
   ```bash
   docker compose -f infrastructure/docker-compose.uat.yml restart backend celery_worker
   ```
3. Verify application health:
   ```bash
   curl -f http://localhost:8000/api/v1/health
   ```
4. Securely decommission and archive the old key.
