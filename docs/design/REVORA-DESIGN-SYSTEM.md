# REVORA Design System Specification

## Mixpanel Modern — Adapted Developer Intelligence Experience

---

## 1. Executive Summary & Design Philosophy

The **REVORA Design System** translates the visual design language of **Mixpanel Modern** into a high-performance, developer-first AI code review and repository intelligence platform. 

Rather than adopting a dark-default developer interface or a generic analytics layout, REVORA combines:
1. **Airy, confident SaaS layouts** with generous, rhythmic whitespace.
2. **Neutral canvas surfaces (`#FAFAFA`)** anchored by pure white component panels (`#FFFFFF`).
3. **Deep ink typography (`#1F2023`)** with tight editorial letter-spacing inspired by Garnett Medium.
4. **Violet-forward product accents** (`#A78BFA`, `#7C3AED`, `#F2F0FF`, `#C956FF`) that denote AI reasoning, review actions, and model intelligence.
5. **Fresh mint highlights (`#C4F1ED`)** for secondary highlights and high-confidence validations.
6. **Restrained borders (`#E7E5EE`) and subtle floating elevation** instead of heavy drop shadows.
7. **Developer-native dark code surfaces (`#0D1117`)** for line diffs, syntax structures, and AST patches, embedded seamlessly within light SaaS containers.

---

## 2. Color Palette & Semantic Tokens

### 2.1 Core Palette

| Token Name | Value | Purpose |
| :--- | :--- | :--- |
| `ink` | `#1F2023` | Primary text, primary CTA buttons, dark brand headers, strong structural accents. |
| `ink-secondary` | `#6E6A7A` | Muted supporting copy, subtitles, metadata badges, timestamps, labels. |
| `canvas` | `#FAFAFA` | Page-level background, creating an airy, bright, low-fatigue workspace. |
| `surface` | `#FFFFFF` | Panels, cards, tables, diff framing, dropdowns, and flyouts. |
| `border` | `#E7E5EE` | Subtle structural dividers, table row lines, input borders. |
| `border-hover` | `#D1CFDB` | Interactive card and input hover transitions. |
| `violet` | `#A78BFA` | Expressive tertiary lavender accent, selection states, active glows. |
| `violet-deep` | `#7C3AED` | Primary interactive violet for AI actions, review reruns, fix proposals. |
| `violet-soft` | `#F2F0FF` | Pale lavender wash for active navigation items, subtle fills, chip tags. |
| `violet-tint` | `#C956FF` | Vivid magenta-violet for expressive highlights, focus halos, brand sparkles. |
| `mint` | `#C4F1ED` | Accent note for verified test runs, accuracy indicators, and fresh highlights. |

### 2.2 Semantic Feedback Palette (WCAG 2.2 AA Compliant)

| Semantic State | Text Color | Background Wash | Border Color | Meaning |
| :--- | :--- | :--- | :--- | :--- |
| **Critical** | `#991B1B` | `#FEF2F2` | `#FCA5A5` | Blocked review gate, CVE/CWE flaw, fatal error. |
| **High** | `#C2410C` | `#FFF7ED` | `#FDBA74` | Prioritized remediation required before merge. |
| **Medium / Warning** | `#B45309` | `#FFFBEB` | `#FCD34D` | Logic defect, non-blocking warning, pending review. |
| **Low / Info** | `#1D4ED8` | `#EFF6FF` | `#93C5FD` | Optimization suggestion, code style, informational. |
| **Success** | `#047857` | `#ECFDF5` | `#A7F3D0` | Passing review gate, clean scan, merged PR. |

---

## 3. Typography & Editorial Hierarchy

REVORA utilizes **Plus Jakarta Sans** for editorial presence and UI controls, combined with **JetBrains Mono** for syntax diffs, file paths, and commit hashes.

```
Headline Display  : 48px / 57.6px / -0.03em / Bold (700)
Headline Large    : 36px / 44.0px / -0.025em / Bold (700)
Headline Medium   : 28px / 34.0px / -0.02em / SemiBold (600)
Headline Small    : 21px / 26.0px / -0.015em / SemiBold (600)
Body Large        : 18px / 28.0px / -0.01em / Regular (400)
Body Medium       : 16px / 25.6px /  0.00em / Regular (400)
Body Small        : 14px / 22.0px / +0.01em / Regular (400)
Label Medium      : 12px / 16.0px / +0.01em / Medium (500)
Label Small       : 11px / 14.0px / +0.02em / SemiBold (600)
Code / Monospace  : 13px / 20.0px /  0.00em / JetBrains Mono (400/500/600)
```

---

## 4. Spacing, Rhythm & Elevation

### 4.1 Spacing Scale
- `xs: 6px` — Compact internal padding, button icons, tag gaps.
- `sm: 14px` — Card header spacing, compact gutters, sidebar item padding.
- `md: 24px` — Grid gaps, section dividers, modal body padding.
- `lg: 48px` — Major section vertical gutters.
- `xl: 96px` — Hero display breathing room.

### 4.2 Border Radius Standards
- `rounded-sm: 4px` — Inline code badges, tags.
- `rounded-md: 10px` — Form inputs, select dropdowns, code snippets.
- `rounded-xl: 14px` — Standard content cards, metric tiles, table containers.
- `rounded-2xl: 18px` — Modals, dialogs, hero preview showcases.
- `rounded-full: 9999px` — Buttons, search bars, status badges, severity indicators.

### 4.3 Elevation & Shadows
- **Card Shadow**: `0 1px 3px 0 rgba(31, 32, 35, 0.04), 0 1px 2px -1px rgba(31, 32, 35, 0.04)`
- **Hover Shadow**: `0 4px 12px 0 rgba(31, 32, 35, 0.08), 0 2px 4px -1px rgba(31, 32, 35, 0.04)`
- **Floating Modal**: `0 10px 25px -3px rgba(31, 32, 35, 0.08), 0 4px 6px -2px rgba(31, 32, 35, 0.04)`
- **Violet Glow**: `0 0 24px rgba(167, 139, 250, 0.25)`

---

## 5. Component Specifications

### 5.1 Buttons (`Button`)
- **Primary Pill**: Background `#1F2023`, text `#FFFFFF`, hover `#2E3036`, active scale `0.98`.
- **Secondary Pill**: Background `#FFFFFF`, text `#1F2023`, border `1px solid #E7E5EE`, hover `#F2F0FF`.
- **Violet Pill**: Background `#7C3AED`, text `#FFFFFF`, hover `#6D28D9`, subtle violet shadow.
- **Ghost Pill**: Transparent background, text `#6E6A7A`, hover `#F2F0FF` with `#1F2023` text.
- **Danger Pill**: Background `#FEF2F2`, text `#991B1B`, border `#FCA5A5`, hover `#FEE2E2`.

### 5.2 Cards & Metric Tiles (`Card`, `MetricCard`)
- White surface `#FFFFFF`, 1px border `#E7E5EE`, `rounded-xl` / `rounded-2xl`.
- Uppercase tracking-wider metric labels in `#6E6A7A`.
- Large bold numbers in `#1F2023`.
- Lavender icon capsule `bg-[#F2F0FF] text-[#7C3AED] border-[#A78BFA]/25`.

### 5.3 Form Controls (`Input`, `Select`)
- White surface `#FFFFFF`, border `#E7E5EE`, `rounded-[10px]`, height 40px.
- Focus state: `ring-2 ring-[#A78BFA]/25 border-[#7C3AED]`.

### 5.4 Data Tables (`Table`)
- Enclosed in `rounded-xl border border-[#E7E5EE] bg-[#FFFFFF]`.
- Sticky/clean header in `bg-[#FAFAFA]/75 text-[11px] font-semibold text-[#6E6A7A] uppercase`.
- Rows with soft hover highlight `hover:bg-[#F2F0FF]/40`.

---

## 6. REVORA-Specific Workspaces

### 6.1 Interactive Diff Viewer & Review Workspace
- **Header**: File path with code icon, additions (`+X` in emerald) and deletions (`-Y` in rose).
- **Code Canvas**: Deep `#0D1117` syntax canvas with high-contrast line numbers (`text-slate-500`) and green/red line diff highlights.
- **Inline AI Finding Card**: Directly embedded below affected diff lines with soft lavender framing, severity pill, CWE / rule identification, rationale, and quick actions ("AI Fix Proposal", "View on GitHub").
- **Side-by-Side Fix Proposal Modal**: Displays original code versus AI remediation with confidence percentage and one-click "Approve & Apply" button.

### 6.2 Security & Vulnerability Center
- Telemetry cards tracking Critical, High, and Remediated security issues.
- Severity pill filters and status dropdowns.
- Triage cards equipped with `data-testid="finding-card"` for automated audit tests, one-click false-positive dismissal dialogs, and remediation snippets.

### 6.3 Code Quality & Velocity Analytics
- CSV, JSON, and Audit Report export triggers.
- Category distribution bars and 7-day review turnaround velocity charts.

---

## 7. Accessibility Standards (WCAG 2.2 AA)

- **Contrast Ratios**: All primary text (`#1F2023` on `#FAFAFA` and `#FFFFFF`) achieves a contrast ratio exceeding **12:1** (far exceeding the 4.5:1 WCAG AA requirement).
- **Focus Rings**: Universal `:focus-visible` ring with `2px solid #7C3AED` and `2px` offset.
- **Keyboard Navigation**: Full tab index traversal across all forms, dialogs, tabs, and action pills.
- **Screen Reader Support**: Semantic HTML tags (`<header>`, `<main>`, `<aside>`, `<nav>`, `<table>`, `aria-label`, `aria-modal`).

---

## 8. Implementation & Verification Summary

The design system is implemented across 100% of the REVORA application:
- Centralized tokens in `frontend/src/lib/tokens.ts` and Tailwind `@theme` in `frontend/src/index.css`.
- 11 Reusable UI and Layout components upgraded.
- 10 Application pages migrated: Landing, Auth, Dashboard, Repositories, Pull Requests, PR Detail Workspace, Security Center, Analytics, Reviews, Settings, and 404.
- All unit tests, Oxlint rules, and production build pipelines pass with zero errors.
