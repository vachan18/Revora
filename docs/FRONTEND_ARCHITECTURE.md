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
| `/auth` | `AuthPage` | Standalone | GitHub OAuth authentication flow & permissions modal |
| `/dashboard` | `DashboardPage` | AppLayout | Central engineering telemetry and PR overview |
| `/repositories` | `RepositoriesPage` | AppLayout | Repository connection, webhook status, and triggers |
| `/pull-requests` | `PullRequestsPage` | AppLayout | Filterable pull request directory and review status |
| `/pull-requests/:id` | `PRDetailPage` | AppLayout | Multi-file diff viewer with inline AI findings |
| `/security` | `SecurityPage` | AppLayout | Vulnerability center, CWE/CVE mappings, and OWASP audit |
| `/analytics` | `AnalyticsPage` | AppLayout | Turnaround times, defect categories, and velocity |
| `/settings/ai` | `AISettingsPage` | AppLayout | AI provider selection, model params, and API keys |
| `/reviews` | `ReviewsPage` | AppLayout | Chronological audit trail of past automated reviews |
| `/settings` | `SettingsPage` | AppLayout | Developer preferences, notifications, and profile |
| `*` | `NotFoundPage` | Standalone | 404 Error handler with dashboard redirect |

---

## Data & API Integration Strategy

1. **Separation of Concerns:** The frontend interacts with backend endpoints strictly through `apiClient` (`src/services/api.ts`).
2. **Offline-First Fixture Discipline:** During frontend foundation work, `src/fixtures/index.ts` provides explicit fixtures. No mock backends or fake responses disguise incomplete endpoints.
3. **Security Discipline:** Untrusted code from pull requests is rendered strictly as text nodes with syntax highlighting, avoiding unsanitized HTML injections.

