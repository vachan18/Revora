# REVORA — Frontend Architecture Specification

## Overview

The REVORA frontend is built as a high-performance, developer-focused Single Page Application (SPA) designed to deliver real-time GitHub Pull Request security reviews and code quality analysis.

## Technology Stack

| Layer | Technology | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Framework** | React | 19.3 | Component rendering & concurrent mode |
| **Language** | TypeScript | 7.0 / Strict | Type safety and domain modeling |
| **Bundler / Tooling** | Vite | 8.3 | Ultra-fast HMR and ESM build pipeline |
| **Styling** | Tailwind CSS v4 | 4.0 | Modern `@theme` CSS token engine |
| **Icons** | Lucide React | 1.72 | Streamlined developer iconography |
| **Routing** | React Router | 7.18 | Nested layouts, dynamic routes, and history |
| **State & Data** | TanStack React Query | 5.107 | Server state caching and revalidation |
| **Notifications** | Sonner | 2.0 | Minimalist dark theme toast notifications |

---

## Design System Tokens

The visual identity follows the approved REVORA design direction:

```css
/* Color Palette */
--color-midnight: #080817;         /* Deep background base */
--color-deep-navy: #101027;        /* Sidebar & elevated surfaces */
--color-surface: #14142B;          /* Cards & panel backgrounds */
--color-surface-hover: #1A1A3E;    /* Interactive card states */
--color-border: #2A2A4A;           /* Subtle container borders */
--color-electric-violet: #8B5CF6;  /* Primary brand accent */
--color-purple-highlight: #A78BFA; /* Active states & icon glow */
--color-white: #F8FAFC;            /* High-contrast headings */
--color-muted: #9696B5;            /* Secondary typography */

/* Severity Hierarchy */
--color-severity-critical: #EF4444; /* Gate-blocking vulnerabilities */
--color-severity-high: #F97316;     /* High priority logic defects */
--color-severity-medium: #F59E0B;   /* Triage required issues */
--color-severity-low: #3B82F6;      /* Code style & maintenance */
--color-severity-info: #6B7280;     /* Informational suggestions */
```

---

## Directory Hierarchy

```
frontend/
├── src/
│   ├── assets/            # Static assets and illustrations
│   ├── components/
│   │   ├── layout/        # AppLayout, Sidebar, Header, MobileNav
│   │   ├── shared/        # MetricCard, SeverityIndicator, StatusBadge, PageHeader, EmptyState, ErrorState, LoadingState
│   │   └── ui/            # Button, Badge, Card, Input, Select, Table, Tabs, Dialog, Avatar, Skeleton, Icons
│   ├── fixtures/          # Development fixtures for offline development (JSDoc @fixture)
│   ├── lib/               # tokens.ts, utils.ts (cn, formatters)
│   ├── pages/             # 11 Application pages + 404
│   ├── services/          # api.ts (ApiClient HTTP layer with error handling)
│   ├── types/             # Domain TypeScript interfaces (matching backend architecture)
│   ├── App.tsx            # QueryClient, RouterProvider & Toast Provider
│   ├── index.css          # Tailwind CSS v4 design tokens and global styles
│   ├── main.tsx           # Application entry point
│   └── router.tsx         # Route registry
├── vite.config.ts         # Vite configuration with @/* alias
└── tsconfig.app.json      # Strict TypeScript config
```

---

## Routing Registry

| Route | View Component | Layout | Purpose |
| :--- | :--- | :--- | :--- |
| `/` | `Navigate` → `/dashboard` | — | Redirect only; the public homepage is the Astro site in `marketing/` (apex domain) |
| `/auth`, `/login` | `AuthPage` | Standalone | Email/password and GitHub OAuth sign-in and sign-up |
| `/onboarding` | `AdminOnboardingWizard` | Standalone | Admin setup wizard: workspace, AI provider, GitHub App, demo review (admin only) |
| `/welcome` | `MemberWelcome` | Standalone | Member and viewer welcome tour: team, GitHub link, review tour |
| `/dashboard` | `DashboardPage` | AppLayout | Central engineering telemetry and PR overview |
| `/repositories` | `RepositoriesPage` | AppLayout | Repository connection, webhook status, and triggers |
| `/pull-requests` | `PullRequestsPage` | AppLayout | Filterable pull request directory and review status |
| `/pull-requests/:id` | `PRDetailPage` | AppLayout | Multi-file diff viewer with inline AI findings |
| `/security` | `SecurityPage` | AppLayout | Vulnerability center, CWE/CVE mappings, and OWASP audit |
| `/analytics` | `AnalyticsPage` | AppLayout | Turnaround times, defect categories, and velocity |
| `/settings/ai` | `AISettingsPage` | AppLayout | AI provider selection, model params, and API keys (admin only) |
| `/ai-usage` | `AIUsagePage` | AppLayout | AI spend, token usage, and budget (admin only) |
| `/notifications` | `NotificationsPage` | AppLayout | Notification inbox and preferences |
| `/reviews` | `ReviewsPage` | AppLayout | Chronological audit trail of past automated reviews |
| `/settings` | `SettingsPage` | AppLayout | Developer preferences, notifications, and profile |
| `*` | `NotFoundPage` | Standalone | 404 Error handler with dashboard redirect |

Every `AppLayout` route sits behind `ProtectedRoute` (session) and then `OnboardingGate` (onboarding state).

---

## Onboarding Flow (Issue #145)

New users are guided before they reach an empty dashboard. The source of truth is the backend: `GET /users/me` carries `onboarding_completed`, and `GET /users/me/onboarding` carries the flow, the saved step, and the Getting Started checklist.

- **Who goes where.** `getOnboardingPath()` (`src/lib/onboarding.ts`) sends an unfinished `admin` to `/onboarding` and an unfinished `member` or `viewer` to `/welcome`. Finished users get `null` and go where they asked.
- **Redirect points.** `AuthPage` applies the rule right after sign-in (email and GitHub OAuth) using the profile `refreshUser()` returns. `OnboardingGate` wraps the app shell and applies it to every deep link and bookmark. Users who predate onboarding are backfilled as completed by migration `0013`, and a profile without the field is treated as completed, so nobody is trapped in the wizard.
- **Wizard state.** Each flow keeps every step's draft in one parent component, so Back and Next never lose input, and saves the step index with `POST /users/me/onboarding/step`. Focus moves to the step heading on each step change. `?step=N` (1-based) deep-links to a step; the dashboard checklist uses it.
- **Skipping.** "Skip to dashboard" calls `POST /users/me/onboarding/complete` with `skipped: true`. The user is not redirected again. An admin without an organization cannot skip the workspace step.
- **Secrets.** The AI provider key exists only in `AIProviderForm` state, is sent once to `POST /settings/ai-providers`, and is cleared after the request whether it succeeded or failed. The UI only shows `masked_api_key`.
- **Demo review.** `DemoPrSimulator` calls `POST /users/me/onboarding/demo-review`, which runs the real static engine on a fixed sample diff. No AI provider or key is used, and the panel is labeled as a sample.
- **Checklist.** `OnboardingChecklist` sits under the dashboard header once onboarding is finished or skipped, until every item is done. Items are computed by the backend from real data (AI provider, GitHub installation, repositories for admins; GitHub link and tour for members). Its collapsed state is a per-browser convenience in `localStorage`. If the status request fails, the banner is hidden.

---

## Data & API Integration Strategy

1. **Separation of Concerns:** The frontend interacts with backend endpoints strictly through `apiClient` (`src/services/api.ts`).
2. **Offline-First Fixture Discipline:** During frontend foundation work, `src/fixtures/index.ts` provides explicit fixtures. No mock backends or fake responses disguise incomplete endpoints.
3. **Security Discipline:** Untrusted code from pull requests is rendered strictly as text nodes with syntax highlighting, avoiding unsanitized HTML injections.

