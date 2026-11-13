# REVORA — UI Component Inventory

This document catalogues all reusable UI and shared components implemented during Phase 1.

---

## 1. Primitives (`src/components/ui/`)

### `Button` (`button.tsx`)
- **Variants:** `primary` (electric violet with hover glow), `secondary` (surface), `outline`, `ghost`, `danger`, `subtle`.
- **Sizes:** `sm`, `md`, `lg`, `icon`.
- **Features:** Built-in animated spinner `isLoading`, `leftIcon`, `rightIcon`, keyboard focus ring, disabled states.

### `Badge` (`badge.tsx`)
- **Variants:** `default`, `secondary`, `outline`, `success`, `warning`, `error`, `info`, `violet`.
- **Sizes:** `sm`, `md`.
- **Usage:** Tagging PR states, languages, webhook health, and system triggers.

### `Card` (`card.tsx`)
- **Sub-components:** `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`.
- **Styling:** Midnight surface background `#14142B` with subtle border `#2A2A4A`.

### `Input` (`input.tsx`)
- **Features:** Embedded `leftIcon` and `rightIcon` support, inline validation `error` messages, violet focus glow.

### `Select` (`select.tsx`)
- **Features:** Custom styled HTML `<select>` with native option rendering, custom focus states, and label wrapper.

### `Dialog` (`dialog.tsx`)
- **Features:** Accessible modal dialog with backdrop blur, click-outside dismissal, ESC handling, and close button.

### `Tabs` (`tabs.tsx`)
- **Features:** Horizontal tab navigation with active indicator, counter pills, and optional leading icons.

### `Table` (`table.tsx`)
- **Sub-components:** `Table`, `TableHeader`, `TableBody`, `TableRow`, `TableHead`, `TableCell`.
- **Features:** Responsive horizontal scroll container, hover states on table rows.

### `Avatar` (`avatar.tsx`)
- **Features:** Image loading with automatic fallback to developer initials; sizes `sm`, `md`, `lg`.

### `Skeleton` (`skeleton.tsx`)
- **Features:** Shimmer pulse animation for loading states.

### `GithubIcon` (`icons.tsx`)
- **Features:** Precise SVG render of GitHub brand mark.

---

## 2. Domain Shared Components (`src/components/shared/`)

### `MetricCard` (`metric-card.tsx`)
- **Props:** `title`, `value`, `icon`, `trend`, `trendValue`, `description`.
- **Usage:** Dashboard KPIs, security flaw counts, and velocity metrics.

### `StatusBadge` (`status-badge.tsx`)
- **Props:** `status: ReviewRunStatus | 'open' | 'closed' | 'merged'`.
- **Usage:** Pull request states and automated review run status indicators.

### `SeverityIndicator` (`severity-indicator.tsx`)
- **Props:** `severity: 'critical' | 'high' | 'medium' | 'low' | 'info'`, `showLabel?: boolean`.
- **Features:** Color-coded pulse dot with contextual background glow.

### `PageHeader` (`page-header.tsx`)
- **Props:** `title`, `description`, `children` (for primary action buttons).
- **Features:** Responsive stack on mobile, horizontal alignment on desktop with bottom separator.

### `EmptyState` (`empty-state.tsx`)
- **Props:** `icon`, `title`, `description`, `actionLabel`, `onAction`.
- **Usage:** Zero-state placeholders for empty search results or unconfigured repos.

### `ErrorState` (`error-state.tsx`)
- **Props:** `title`, `message`, `onRetry`.
- **Usage:** Graceful error boundary feedback with retry triggers.

### `LoadingState` (`loading-state.tsx`)
- **Variants:** `'page'`, `'card'`, `'table'`, `'list'`.
- **Usage:** Skeleton layouts rendered during data queries.

---

## 3. Layout Systems (`src/components/layout/`)

### `Sidebar` (`sidebar.tsx`)
- **Features:** Collapsible navigation (w-64 to w-18) with active route indicator, notification counters, and persistent developer profile footer.

### `Header` (`header.tsx`)
- **Features:** Global search bar, critical security banner trigger, notifications bell, and GitHub repository shortcut.

### `MobileNav` (`mobile-nav.tsx`)
- **Features:** Responsive slide-over drawer triggered on mobile/tablet viewports.

### `AppLayout` (`app-layout.tsx`)
- **Features:** Master viewport scaffolding wrapping `<Sidebar />`, `<Header />`, and `<Outlet />`.

