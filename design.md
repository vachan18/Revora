---
codename: Violet Orbit
description: A premium developer-first SaaS design system combining
  Mixpanel clarity, Juspay dark surfaces, Linear interaction precision,
  and Sentry technical hierarchy.
name: REVORA Unified Design System
product: REVORA
tagline: AI that reviews. Intelligence that protects.
version: 1.0
---

# REVORA Unified Design System

## 1. Design philosophy

REVORA is an AI-powered GitHub Pull Request review and security
intelligence platform. Its interface must communicate precision, trust,
technical depth, clarity, and control.

This system combines complementary references without copying any
product:

-   **Mixpanel:** airy layouts, violet identity, analytics clarity, and
    generous whitespace.
-   **Juspay:** disciplined dark surfaces, tonal layering, restrained
    elevation, and enterprise confidence.
-   **Linear:** interaction quality, navigation precision, compact
    workflows, and keyboard accessibility.
-   **Sentry:** technical information hierarchy, issue investigation,
    security triage, and event timelines.
-   **GitHub conventions:** familiar pull-request workflows, code-diff
    readability, inline review context, and repository states.

The result must remain recognizably REVORA. Do not copy another
product's exact layouts, components, icons, wording, or brand identity.

### Core principles

1.  Clarity before decoration.
2.  Information density with breathing room.
3.  Trust through accurate data and truthful states.
4.  Consistent interactions across the product.
5.  Light and dark are both first-class themes.
6.  Accessibility by default; colour is never the only status indicator.
7.  Motion must explain state or guide attention, never distract.

## 2. Brand identity

**Personality:** intelligent, precise, secure, calm, technical,
dependable, modern, enterprise-ready.

**Brand accent:** REVORA retains its violet identity. Juspay-inspired
blue is not the primary brand colour. Blue may be used sparingly for
informational states or charts.

**Visual signature:** - Violet for brand identity, active navigation,
selected controls, focus states, and AI-related emphasis. - Semantic
colours reserved for security severity and system states. - Neutral
surfaces carry most of the interface. - Borders and tonal layers
establish structure instead of heavy shadows. - Rounded geometry is
consistent, but technical surfaces should not all be pill-shaped.

## 3. Colour tokens

Define all colours as central design tokens / CSS custom properties.
Avoid arbitrary one-off colours.

### 3.1 Light theme

| Token | Hex | Usage |
| :--- | :--- | :--- |
| `--color-bg` | `#FAFAFA` | Main application canvas |
| `--color-surface` | `#FFFFFF` | Cards, panels, popovers |
| `--color-surface-raised` | `#FFFFFF` | Modals and elevated surfaces |
| `--color-surface-subtle` | `#F5F4F8` | Secondary panels |
| `--color-surface-selected` | `#F2F0FF` | Selected navigation and rows |
| `--color-text-primary` | `#1F2023` | Main text |
| `--color-text-secondary` | `#6E6A7A` | Supporting text |
| `--color-text-muted` | `#858190` | Tertiary text; verify contrast |
| `--color-border` | `#E7E5EE` | Default borders |
| `--color-border-strong` | `#D7D3E1` | Emphasized borders |
| `--color-brand` | `#8B5CF6` | REVORA violet |
| `--color-brand-strong` | `#7C3AED` | Strong brand emphasis |
| `--color-brand-soft` | `#F2F0FF` | Violet-tinted surfaces |
| `--color-brand-hover` | `#6D35D4` | Hover / active brand controls |
| `--color-brand-contrast` | `#FFFFFF` | Text on brand-filled controls |
| `--color-accent-mint` | `#C4F1ED` | Secondary accent, used sparingly |
| `--color-focus` | `#8B5CF6` | Keyboard focus ring |

### 3.2 Dark theme

Juspay-inspired near-black surfaces and tonal separation, while
preserving REVORA violet.

| Token | Hex | Usage |
| :--- | :--- | :--- |
| `--color-bg` | `#111116` | Main application canvas |
| `--color-surface` | `#191920` | Cards and primary panels |
| `--color-surface-raised` | `#22222B` | Modals and popovers |
| `--color-surface-subtle` | `#1D1D25` | Secondary surfaces |
| `--color-surface-selected` | `#292238` | Selected navigation and rows |
| `--color-text-primary` | `#F4F2F8` | Main text |
| `--color-text-secondary` | `#AAA5B8` | Supporting text |
| `--color-text-muted` | `#858092` | Tertiary text; verify contrast |
| `--color-border` | `#34313F` | Default borders |
| `--color-border-strong` | `#494454` | Emphasized borders |
| `--color-brand` | `#A78BFA` | REVORA violet in dark mode |
| `--color-brand-strong` | `#B69CFF` | Strong brand emphasis |
| `--color-brand-soft` | `#2A223B` | Violet-tinted surfaces |
| `--color-brand-hover` | `#C4B0FF` | Hover / active controls |
| `--color-brand-contrast` | `#17131F` | Text on light-violet controls |
| `--color-accent-mint` | `#8FE5D9` | Secondary accent, used sparingly |
| `--color-focus` | `#B69CFF` | Keyboard focus ring |

### 3.3 Semantic status colours

Use consistently across dashboard metrics, notifications, PR inspection,
security findings, toasts, charts, and audit history.

| Token | Light | Dark | Meaning |
| :--- | :--- | :--- | :--- |
| `--color-critical` | `#C62845` | `#FF647C` | Critical risk / blocker |
| `--color-critical-soft` | `#FDECEF` | `#3A2029` | Critical background |
| `--color-high` | `#B45309` | `#F6AD55` | High severity |
| `--color-high-soft` | `#FFF4E5` | `#382B1D` | High background |
| `--color-medium` | `#946200` | `#E8C66A` | Medium severity |
| `--color-medium-soft` | `#FFF8DB` | `#38321F` | Medium background |
| `--color-low` | `#2563A6` | `#75B8F5` | Low severity / informational |
| `--color-low-soft` | `#EAF4FF` | `#1D2D3D` | Low background |
| `--color-success` | `#16845B` | `#55C99A` | Verified success / resolved |
| `--color-success-soft` | `#E8F7F0` | `#1D352C` | Success background |
| `--color-warning` | `#A85B08` | `#F2A64A` | Warning |
| `--color-warning-soft` | `#FFF3E3` | `#392B1B` | Warning background |
| `--color-info` | `#315EAD` | `#83AFFF` | Informational state |
| `--color-info-soft` | `#EDF3FF` | `#202D45` | Informational background |

Do not rely on colour alone. Pair severity with text labels and icons.
Verify foreground/background combinations against WCAG 2.2 AA.

### 3.4 Data visualization palette

Use a controlled palette, not every colour at once: - Brand violet
`#8B5CF6` - Indigo `#6366F1` - Blue `#3B82F6` - Mint `#14B8A6` - Amber
`#D97706` - Rose `#E11D48` - Neutral `#8B8796`

Use accessible lighter variants in dark mode. Charts must remain
understandable for common colour-vision deficiencies through labels,
shapes, or patterns.

## 4. Typography

### Font families

-   **Primary UI and body:** Plus Jakarta Sans
-   **Secondary UI / labels:** General Sans
-   **Code, diffs, identifiers, logs:** JetBrains Mono
-   Provide system fallbacks if a font cannot load.

### Type scale

| Token | Font | Size | Weight | Line height | Usage |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `display-xl` | Plus Jakarta Sans | 56px | 600 | 1.12 | Marketing hero |
| `display-lg` | Plus Jakarta Sans | 48px | 600 | 1.15 | Marketing headline |
| `heading-xl` | Plus Jakarta Sans | 36px | 600 | 1.2 | Major page heading |
| `heading-lg` | Plus Jakarta Sans | 28px | 600 | 1.25 | Section heading |
| `heading-md` | Plus Jakarta Sans | 22px | 600 | 1.3 | Card / panel heading |
| `heading-sm` | Plus Jakarta Sans | 18px | 600 | 1.35 | Compact heading |
| `body-lg` | Plus Jakarta Sans | 16px | 400 | 1.6 | Introductory body |
| `body-md` | Plus Jakarta Sans | 14px | 400 | 1.55 | Default product text |
| `body-sm` | Plus Jakarta Sans | 13px | 400 | 1.5 | Supporting text |
| `label-md` | General Sans | 13px | 600 | 1.4 | Form labels and controls |
| `label-sm` | General Sans | 12px | 600 | 1.35 | Badges and compact labels |
| `caption` | General Sans | 11px | 500 | 1.4 | Timestamps / tertiary metadata |
| `code-md` | JetBrains Mono | 13px | 400 | 1.55 | Code and diffs |
| `code-sm` | JetBrains Mono | 12px | 400 | 1.5 | Inline code / metadata |

Rules: - Do not use 11px text for important information. - Use uppercase
and letter spacing only for short eyebrow labels. - Use tabular numerals
for metrics, counts, durations, and timestamps. - Code must never use
the body font. - Long repository names and user content must wrap
safely.

## 5. Spacing and layout

Use a 4px base spacing scale.

| Token | Value |
| :--- | :--- |
| `space-0` | 0px |
| `space-1` | 4px |
| `space-2` | 8px |
| `space-3` | 12px |
| `space-4` | 16px |
| `space-5` | 20px |
| `space-6` | 24px |
| `space-8` | 32px |
| `space-10` | 40px |
| `space-12` | 48px |
| `space-16` | 64px |
| `space-20` | 80px |
| `space-24` | 96px |

### Product layout

-   Expanded sidebar: 224–248px; collapsed: 64–72px.
-   Topbar: 56–64px.
-   Main content max width: 1440px for overview pages; wider for
    code-review workspaces.
-   Horizontal content padding: 24–40px by viewport.
-   Standard card padding: 20–24px.
-   Dense technical panels: 12–16px.
-   Product section spacing: 24–32px.
-   Marketing section spacing: 64–96px.
-   Never use 150px section spacing inside dashboards or technical
    workflows.

### Information density

-   **Comfortable:** Dashboard, account settings, onboarding.
-   **Standard:** Repositories, PR lists, notifications, analytics.
-   **Compact:** Code diffs, security findings, audit logs, technical
    event streams.

Density can vary by page, but typography, spacing tokens, and
interaction patterns must remain consistent.

## 6. Shape, borders, and elevation

### Radius tokens

| Token | Value | Usage |
| :--- | :--- | :--- |
| `radius-xs` | 4px | Tiny indicators |
| `radius-sm` | 6px | Inputs / compact controls |
| `radius-md` | 10px | Buttons / menus |
| `radius-lg` | 14px | Standard cards / panels |
| `radius-xl` | 20px | Large surfaces / modals |
| `radius-2xl` | 24px | Special marketing surfaces |
| `radius-full` | 9999px | Pills, avatars, chips |

Use 10–14px for most product surfaces. Reserve pill geometry for chips,
selectors, and selected button styles.

### Borders and elevation

-   Standard border: 1px solid `--color-border`.
-   Strong border: 1px solid `--color-border-strong`.
-   Avoid bright borders on every card.
-   Use separators to organize content without boxing every element.
-   Prefer tonal layering over shadows.
-   Cards generally use no shadow or a subtle shadow.
-   Popovers and modals use restrained shadows plus clear borders.
-   Avoid strong glows, glassmorphism, and stacked shadows.

## 7. Component specifications

### Buttons

| Variant | Height | Radius | Usage |
| :--- | :--- | :--- | :--- |
| Primary | 40px | 10px or full | Main action |
| Secondary | 40px | 10px or full | Secondary action |
| Tertiary / Ghost | 36px | 8px | Low-emphasis action |
| Destructive | 40px | 10px | Destructive action |
| Compact | 32px | 8px | Dense tables / toolbars |
| Marketing CTA | 48px | full | Marketing pages |

States: default, hover, active, focus-visible, disabled, loading.

-   Primary actions use REVORA violet.
-   Dark neutral buttons may be used for secondary emphasis.
-   Do not communicate disabled state through opacity alone.
-   Loading buttons prevent duplicate submissions.
-   Icon-only buttons require accessible labels.

### Inputs and selects

-   Standard height: 40px.
-   Compact height: 34–36px.
-   Radius: 8–10px.
-   Background: theme surface.
-   Border: theme border.
-   Focus: visible 2px focus ring with offset.
-   Include labels, helper text, validation messages, and disabled
    states.
-   Placeholder text is never the only label.

### Cards and panels

-   Standard padding: 20–24px.
-   Compact padding: 12–16px.
-   Radius: 14px.
-   Surface: `--color-surface`.
-   Border: `--color-border`.
-   Use cards only for meaningful grouping; avoid unnecessary nested
    cards.

### Navigation

-   Consistent sidebar across authenticated pages.
-   Active state uses violet text/icon and soft violet surface.
-   Only one primary navigation item is active at a time.
-   Badges reflect real counts and distinguish unread alerts from active
    security findings.
-   Collapsed navigation has accessible tooltips.
-   Topbar actions remain consistent across routes.

### Badges and chips

Use semantic variants: neutral, brand, success, warning, high, critical,
info. - Compact height: 22–24px. - Keep labels short. - Avoid red for
ordinary notifications. - Include textual severity labels for security
findings.

### Tables and lists

-   Clear column hierarchy and consistent row heights.
-   Support loading, empty, error, and populated states.
-   Use pagination or virtualization when appropriate.
-   Keep filters discoverable and keyboard accessible.
-   Critical security information must not be truncated without a way to
    inspect it.

### Modals and drawers

-   Clear title and purpose.
-   Standard width: 480–640px depending on task.
-   Responsive width on mobile.
-   Correct focus trapping and focus restoration.
-   Escape closes dismissible dialogs.
-   Prevent background scroll when appropriate.
-   Destructive actions require clear confirmation.

### Toasts

-   Short-lived feedback only, not persistent alerts.
-   Types: success, error, warning, info.
-   Avoid duplicate toasts.
-   Provide dismiss controls.
-   Critical security findings remain in the persistent notification
    centre after the toast disappears.

## 8. REVORA product-specific patterns

### Dashboard — Mixpanel + Linear

-   Clear summary metrics.
-   Real review activity.
-   Accurate security overview.
-   Meaningful time ranges.
-   Visible data freshness.
-   No decorative metrics without backend support.

### Repository management — Linear + Vercel

Show repository identity, owner, GitHub App installation state,
permission state, webhook health, last successful sync, auto-review
state, and clear connect/reconnect/troubleshoot actions.

Never show "Webhook Active" or "Auto-Review ON" unless confirmed by
backend state.

### Pull Request inspection — GitHub + Linear

-   Clear PR metadata and lifecycle.
-   Readable code diffs.
-   Added / removed line styling.
-   Inline findings with line anchors.
-   Review summary and severity.
-   File navigation.
-   Actionable remediation.
-   Human approval and verification states only where implemented.

Code diff surfaces may use a dedicated technical surface in either
theme, provided contrast and consistency are preserved.

### Security Center — Sentry + Juspay

-   Strong severity hierarchy.
-   Critical, high, medium, and low categories.
-   Finding title and explanation.
-   Affected repository, PR, file, and line.
-   CWE/CVE reference when available.
-   Evidence and confidence where supported.
-   Remediation status.
-   Verified resolution state.

An empty list means no findings are currently returned by configured
scans; it does not guarantee that a repository is secure.

### Analytics — Mixpanel

-   Date range selector.
-   Clear metric definitions.
-   Sample size and calculation context.
-   Historical comparisons.
-   Accessible charts.
-   Empty and insufficient-data states.

Never fabricate accuracy, latency, hallucination, or remediation
metrics.

### Review history — Sentry

-   Chronological events.
-   Actor and model information where available.
-   Review duration.
-   Result and findings.
-   Links to PR and repository.
-   Failure details without secrets.
-   Filterable and searchable history.

### AI Settings — Linear + Vercel

-   Provider and model identity.
-   Connection status.
-   Last successful test.
-   Configuration state.
-   Secure credential handling.
-   Fallback status only when actually configured and working.

### Notification Intelligence

-   One global notification bell.
-   Persistent notification centre.
-   Accurate unread count.
-   Category and severity filters.
-   Read/unread state.
-   Actionable navigation to source event.
-   Real-time updates where supported.
-   Backend-persisted user preferences.
-   Distinguish unread notifications from active vulnerabilities and
    alert counts.

### Account settings

-   Profile and identity.
-   GitHub connection.
-   Notification preferences.
-   Theme preference.
-   Session and security settings where implemented.
-   Clear save and error feedback.

## 9. Theme behavior

REVORA supports Light, Dark, and System.

Requirements: 1. Centralized theme tokens. 2. Persist explicit user
preference. 3. Respect OS preference when System is selected. 4. Prevent
flash of the wrong theme during initial render. 5. Update all shared
components and charts. 6. Ensure dialogs, dropdowns, code diffs, toasts,
and notification surfaces support both themes. 7. Test all major pages
in both themes. 8. Do not invert the entire interface with CSS filters.

Theme must remain consistent across route transitions and browser
refreshes.

## 10. Motion and interaction

-   Hover transitions: 120–180ms.
-   Small state transitions: 150–220ms.
-   Popovers and dropdowns: 160–220ms.
-   Modal transitions: 180–240ms.
-   Page transitions: subtle and optional.

Prefer opacity and transform animations. Avoid animating large layout
dimensions. Respect `prefers-reduced-motion`; essential information and
interactions must remain available.

## 11. Accessibility

Target WCAG 2.2 AA.

-   Meet applicable text contrast thresholds.
-   Interactive targets should generally be at least 24×24 CSS pixels;
    44×44 preferred for primary touch interactions.
-   Visible keyboard focus.
-   Semantic HTML.
-   Correct accessible names and roles.
-   Keyboard-operable menus, dialogs, filters, and tables.
-   Screen-reader announcements for asynchronous status changes.
-   Never communicate status through colour alone.
-   Respect reduced motion.
-   Ensure zoom and text scaling do not break layouts.

## 12. Responsive behavior

Support at minimum: - 1920px desktop - 1440px desktop - 1280px laptop -
1024px tablet landscape - 768px tablet - 390px mobile - 360px small
mobile

Rules: - Sidebar collapses or becomes a mobile navigation drawer. -
Tables become horizontally scrollable or use an appropriate mobile
layout. - Code review remains usable on narrow screens. - Modals fit
within the viewport. - Notification popovers do not overflow the
screen. - No horizontal page overflow. - Reorganize content
intentionally; do not simply shrink desktop layouts.

## 13. Content and data integrity

-   Never fabricate metrics, findings, repositories, review outcomes,
    provider health, or user activity.
-   Use consistent data sources for global and page-level counts.
-   Distinguish active findings, unread notifications, and historical
    alerts.
-   Show timestamps and data freshness where useful.
-   Define empty, loading, error, stale, and partial-data states.
-   Never show success when an API call failed.
-   Do not leave fixture/mock data visible in production-facing states.
-   Clearly label demo data when demo mode is intentionally used.

## 14. Design token implementation

Implement through centralized, typed tokens.

Recommended groups: - `color` - `typography` - `spacing` - `radius` -
`border` - `shadow` - `z-index` - `motion` - `density` - `breakpoint`

Requirements: - Use CSS custom properties or the project's existing
token architecture. - Avoid scattered hardcoded values. - Keep component
variants consistent. - Do not introduce unnecessary dependencies. -
Preserve the current frontend framework and architecture. - Document
exceptions. - Ensure tokens work in both themes. - Provide reusable
components for common patterns.

## 15. Quality assurance checklist

### Visual

-   [ ] All pages use shared design tokens.
-   [ ] Light and dark themes are complete.
-   [ ] Typography hierarchy is consistent.
-   [ ] Spacing and radii are consistent.
-   [ ] Status colours are semantically correct.
-   [ ] No unnecessary cards or decoration.
-   [ ] No clipped or overlapping content.

### Interaction

-   [ ] Buttons have all required states.
-   [ ] Forms have validation and feedback.
-   [ ] Modals support keyboard interaction.
-   [ ] Navigation active state is correct.
-   [ ] Toasts and notifications behave consistently.
-   [ ] Theme persists correctly.

### Accessibility and responsiveness

-   [ ] Keyboard navigation works.
-   [ ] Focus states are visible.
-   [ ] Contrast is verified.
-   [ ] Reduced motion is respected.
-   [ ] Desktop, tablet, and mobile layouts are tested.
-   [ ] No horizontal overflow.

### Data integrity

-   [ ] Metrics come from real sources.
-   [ ] Notification counts are accurate.
-   [ ] Security counts are consistent.
-   [ ] Repository connection states are truthful.
-   [ ] Loading, empty, error, and stale states are implemented.

### Delivery

-   [ ] Design token documentation is updated.
-   [ ] Component inventory is documented.
-   [ ] Before-and-after screenshots are captured.
-   [ ] Automated tests pass.
-   [ ] Known limitations are documented.

## 16. Final design principle

REVORA should feel like an original premium engineering platform.

It combines Mixpanel's clarity and violet-forward brand expression,
Juspay's disciplined dark surfaces and enterprise confidence, Linear's
product precision and interaction quality, Sentry's technical
investigation and security hierarchy, and GitHub's familiar developer
workflows.

Do not copy any reference product. Use these references to inform an
original, coherent REVORA design language.

**The goal is not to make REVORA more decorative. The goal is to make
complex engineering and security information clear, trustworthy,
actionable, and effortless to navigate.**
