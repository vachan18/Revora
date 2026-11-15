# Organization & Role-Based Access Control (RBAC) Architecture

## 1. Executive Summary

REVORA implements strict enterprise multi-tenancy and role-based access control (RBAC). Workspaces, team hierarchies, repository linkages, and analysis policies are scoped by organization boundaries, preventing cross-tenant leakage and privilege escalation.

---

## 2. Multi-Tenant Architecture & Workspace Hierarchy

```
Organization (Root Tenant Boundary)
 ├── Memberships (User + Role)
 ├── Invitations (Token-based onboarding)
 ├── Organization Review Policies (Enforcement standards, rule overrides)
 ├── Repositories (GitHub App installations)
 │    ├── Pull Requests
 │    │    ├── Reviews (AST + LLM multi-model analysis)
 │    │    └── Findings (Triaged security & quality alerts)
 │    │         └── Fix Proposals (Sandboxed automated remediations)
 └── Usage & Quotas (Review jobs, seats, tier-based rate caps)
```

### Tenant Isolation Model
1. **Database-Level Isolation**: Every core entity (`Repository`, `AuditLog`, `OrganizationMember`, `OrganizationInvitation`) references a foreign key `organization_id`.
2. **Session Context Enforcing**: API dependencies (`get_current_user`, `get_current_active_user`) resolve tenant scope. When accessing repository or review resources, services verify the authenticated user's organization membership.
3. **Cross-Tenant Ingress Defense**: Foreign resource access attempts across organizations trigger HTTP 403 Forbidden with comprehensive security audit logging.

---

## 3. Role-Based Access Control (RBAC) Matrix

| Permission / Action | Admin | Maintainer | Member | Viewer |
|---|:---:|:---:|:---:|:---:|
| **Organization Management** | | | | |
| View Organization & Members | ✅ | ✅ | ✅ | ✅ |
| Update Org Details & Billing Plan | ✅ | ❌ | ❌ | ❌ |
| Invite New Team Members | ✅ | ✅ | ❌ | ❌ |
| Change Member Roles | ✅ | ❌ | ❌ | ❌ |
| Remove Members from Org | ✅ | ❌ | ❌ | ❌ |
| **Review Policies & Configuration** | | | | |
| View Review Policies | ✅ | ✅ | ✅ | ✅ |
| Update Review Policies & Rules | ✅ | ✅ | ❌ | ❌ |
| Install / Uninstall Repositories | ✅ | ✅ | ❌ | ❌ |
| **Reviews & Findings** | | | | |
| Trigger Manual PR Reviews | ✅ | ✅ | ✅ | ❌ |
| View PR Reviews & Findings | ✅ | ✅ | ✅ | ✅ |
| Update Finding Status (Accept/False Positive) | ✅ | ✅ | ✅ | ❌ |
| Request AI Fix Proposals | ✅ | ✅ | ✅ | ❌ |
| Approve / Apply AI Fix Proposals | ✅ | ✅ | ❌ | ❌ |
| **Audit & Exports** | | | | |
| Export Findings (CSV / JSON) | ✅ | ✅ | ✅ | ✅ |
| Export Executive Audit Report (HTML) | ✅ | ✅ | ✅ | ❌ |
| View Security Audit Logs | ✅ | ❌ | ❌ | ❌ |

---

## 4. Team Member Invitations & Lifecycle

1. **Invitation Generation**: Admins or Maintainers issue an invitation specifying recipient email and target role (`admin`, `maintainer`, `member`, `viewer`).
2. **Cryptographic Token Issuance**: A cryptographically random token (`secrets.token_urlsafe(32)`) is generated and hashed/stored with a 7-day expiration timestamp (`expires_at`).
3. **Invitation Acceptance**: Upon receiving the link (`/join?token=<token>`), the authenticated user claims the invitation.
   - Idempotent registration: If user already belongs to the organization, membership is updated or validated without duplication.
   - Consumed invitations transition status to `accepted` and record the accepting `user_id`.
4. **Self-Demotion / Last-Admin Guard**: Admins cannot demote or remove themselves if they are the sole remaining administrator of the organization.

---

## 5. Usage & Quotas by Tier

REVORA enforces tiered usage policies to prevent resource exhaustion and manage cloud LLM API costs:

| Tier | Active Repositories | Team Members | Monthly Review Jobs | Concurrency Cap |
|---|:---:|:---:|:---:|:---:|
| **Free** | Up to 3 | Up to 5 | 100 | 2 concurrent |
| **Team** | Up to 15 | Up to 25 | 1,000 | 5 concurrent |
| **Pro** | Up to 50 | Up to 100 | 5,000 | 10 concurrent |
| **Enterprise** | Unlimited | Unlimited | Unlimited | Configurable / Dedicated |

Quota checks occur during webhook ingestion and manual review job dispatch. When quota is exceeded, jobs are rejected with `429 Too Many Requests` or queued with a descriptive warning notification.
