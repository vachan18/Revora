# REVORA Design System Specification

## Mixpanel Modern — Dual Theme Architecture (Light + Dark + System)

---

## 1. Executive Summary & Design Philosophy

The **REVORA Design System** translates the visual design language of **Mixpanel Modern** into a high-performance, developer-first AI code review and repository intelligence platform with complete **Dual Theme (Light & Dark)** support.

Rather than adopting a monotone dark-only aesthetic or a generic white-label layout, REVORA provides:
1. **Airy, confident Light Mode** on a `#FAFAFA` neutral canvas with pure `#FFFFFF` surfaces, deep ink typography (`#1F2023`), and violet accents.
2. **Refined, non-pure-black Dark Mode** on a `#111116` canvas with `#191920` surfaces, `#22222B` elevated cards, `#F4F2F8` primary ink, `#34313F` borders, and `#8FE5D9` mint accents.
3. **OS System Preference Synchronization** via `(prefers-color-scheme: dark)` media query listener.
4. **Zero-Flash Initialization** via inline execution before DOM hydration.
5. **Developer-native dark code surfaces (`#0D1117`)** for line diffs, syntax structures, and AST patches, embedded seamlessly within both light and dark layouts.
6. **Accessible WCAG 2.2 AA Contrast & Focus** across all controls and indicators.

---

## 2. Dual-Theme Color Palette & Semantic Tokens

### 2.1 Core Palette Matrix

| Token Name | Light Theme | Dark Theme | Purpose & Component Usage |
| :--- | :--- | :--- | :--- |
| `canvas` / `background` | `#FAFAFA` | `#111116` | Main application canvas background |
| `surface` | `#FFFFFF` | `#191920` | Cards, panels, dropdowns, table bodies |
| `surface-elevated` | `#FFFFFF` | `#22222B` | Modals, flyouts, floating action containers |
| `surface-hover` | `#F8F7FC` | `#22222C` | Hover state for interactive list rows |
| `surface-active` | `#F2F0FF` | `#2B2A38` | Active/selected state for list rows |
| `ink` (primary text) | `#1F2023` | `#F4F2F8` | Display headlines, titles, active labels |
| `ink-secondary` | `#6E6A7A` | `#AAA5B8` | Metadata, timestamps, subtitles, muted labels |
| `border` | `#E7E5EE` | `#34313F` | Component borders, card frames, separators |
| `border-hover` | `#D1CFDB` | `#484457` | Interactive border hover highlights |
| `violet` | `#A78BFA` | `#A78BFA` | Primary brand violet, icons, glows |
| `violet-deep` | `#7C3AED` | `#8B5CF6` | Primary CTAs, active pills, step indicators |
| `violet-soft` | `#F2F0FF` | `rgba(167,139,250,0.12)` | Subtle lavender wash behind badges and active items |
| `violet-tint` | `#C956FF` | `#C956FF` | Brand glow gradients, sparkle badges |
| `accent` / `mint` | `#C4F1ED` | `#8FE5D9` | High-confidence indicators, verified tags |
| `coral` | `#FF5A5F` | `#FF5A5F` | Critical severity, failure states |

---

### 2.2 Semantic Severity Indicators (Dual Theme Contrast)

| Severity | Light Theme (Badge / Text) | Dark Theme (Badge / Text) | Indicator Meaning |
| :--- | :--- | :--- | :--- |
| **Critical** | `#FEF2F2` / `#991B1B` | `rgba(255,90,95,0.15)` / `#FCA5A5` | Blocked review gate, CVE flaw, fatal security issue |
| **High** | `#FFF7ED` / `#C2410C` | `rgba(249,115,22,0.15)` / `#FDBA74` | Prioritized remediation required |
| **Medium** | `#FFFBEB` / `#B45309` | `rgba(245,158,11,0.15)` / `#FCD34D` | Logic defect, warning, pending action |
| **Low** | `#EFF6FF` / `#1D4ED8` | `rgba(59,130,246,0.15)` / `#93C5FD` | Optimization suggestion, code style |
| **Info** | `#F8FAFC` / `#475569` | `rgba(170,165,184,0.15)` / `#AAA5B8` | Informational audit note |

---

## 3. Theme Architecture & Implementation

### 3.1 Three Theme Options
1. **Light**: Explicit light mode.
2. **Dark**: Explicit dark mode.
3. **System**: Automatically matches operating system appearance preference (`(prefers-color-scheme: dark)`).

### 3.2 State Management & Persistence
- Managed via `frontend/src/context/theme-context.tsx` and accessible hook `useTheme()` in `frontend/src/hooks/useTheme.ts`.
- Persisted in browser `localStorage` under key `revora-theme`.
- Synchronized across browser tabs via window `storage` event listeners.
- Real-time OS theme tracking via `window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', ...)`.

### 3.3 Zero-Flash Initialization
Implemented directly in `frontend/index.html` inside `<head>` prior to script execution and stylesheet painting:
```html
<script>
  (function() {
    try {
      var t = localStorage.getItem('revora-theme') || 'system';
      var isDark = t === 'dark' || (t === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
      if (isDark) {
        document.documentElement.classList.add('dark');
        document.documentElement.style.colorScheme = 'dark';
        document.documentElement.setAttribute('data-theme', 'dark');
      } else {
        document.documentElement.classList.remove('dark');
        document.documentElement.style.colorScheme = 'light';
        document.documentElement.setAttribute('data-theme', 'light');
      }
    } catch (e) {}
  })();
</script>
```

---

## 4. Typography & Editorial Hierarchy

REVORA utilizes **Plus Jakarta Sans** for editorial presence and UI controls, combined with **JetBrains Mono** for syntax diffs, file paths, and commit hashes.

```
Headline Display  : 48px / 57.6px / -0.03em / Bold (700)
Headline Large    : 36px / 44.0px / -0.025em / Bold (700)
Headline Medium   : 28px / 34.0px / -0.02em / SemiBold (600)
Headline Small    : 21px / 26.0px / -0.015em / SemiBold (600)
Body Large        : 18px / 28.0px / -0.01em / Regular (400)
Body Medium       : 16px / 25.6px / 0.00em  / Regular (400)
Body Small        : 14px / 22.0px / +0.01em / Regular (400)
Label Large       : 14px / 20.0px / Medium (500)
Label Medium      : 12px / 16.0px / Medium (500)
Label Small       : 11px / 14.0px / +0.02em / SemiBold (600)
Code / Monospace  : 13px / 20.0px / JetBrains Mono
```

---

## 5. Component Behavior Across Themes

1. **Header & Navigation (`Header`, `Sidebar`, `MobileNav`)**:
   - Includes accessible `<ThemeToggle />` button displaying current theme icon (`Sun`, `Moon`, or `Laptop`).
   - Supports keyboard accessibility (`aria-haspopup="menu"`, Escape key dismissal, outside click detection).
   - In Dark mode, sidebar rail and header use `#191920` with `#34313F` divider borders.

2. **Application Settings (`SettingsPage`)**:
   - Comprehensive theme preference selector with interactive cards for Light, Dark, and System.
   - Live color palette swatch preview displaying active canvas, surface, ink, violet, and accent values for the currently resolved theme.

3. **Code Diffs & Syntax Workspace (`DiffViewer`)**:
   - Syntax lines render on an ergonomic dark surface (`#0D1117`) in both themes for maximum contrast and reduced eye strain.
   - Enclosing cards, header tabs, and inline AI finding comment boxes seamlessly follow the active theme (`#FFFFFF` in light mode, `#191920` in dark mode).

4. **Notifications & Feedback (`Toaster`)**:
   - Integrated with Sonner, using `theme={resolvedTheme}` and `var(--color-surface)` / `var(--color-border)` / `var(--color-ink)` tokens.

---

## 6. Accessibility & Compliance (WCAG 2.2 AA)

- **Contrast Ratios**: All text tokens (`ink` on `canvas` / `surface`) achieve a minimum contrast ratio of 7:1 in Light Mode and 12:1 in Dark Mode (exceeding WCAG AAA).
- **Secondary Text**: `ink-secondary` achieves > 4.5:1 against surfaces in both themes.
- **Focus Rings**: `2px solid var(--theme-violet-deep)` with `2px` offset ensures consistent, visible keyboard focus indicators.
- **Color Independence**: Status badges and severity indicators combine color, text labels, and geometric icons.

---

## 9. Homepage Architecture & Interactive Experience Design

### 9.1 Design Principles for the Developer Landing Experience
- **Immediate Credibility**: Communicates genuine technical capability (AST parsing, caller dependency graphs, CWE vulnerability taxonomy) without hyperbole or fabricated accuracy numbers.
- **Interactive Product Simulation**: Prospective developers can experience realistic pull request reviews (`jwt_handler.py`, `billing.py`, `cache_service.py`) directly from the homepage, toggling severity findings and testing one-click fix proposal staging.
- **Dual-Theme Harmonization**: The entire landing experience dynamically adapts to Light Mode (`#FAFAFA` canvas / `#FFFFFF` surface) and Dark Mode (`#111116` canvas / `#191920` surface), while maintaining dark code syntax highlighting (`#0D1117`) across both themes for readability.
- **Four-Stage Workflow Progression**: Visualizes the end-to-end pull request review lifecycle (`01 GitHub Pull Request` → `02 Code Analysis` → `03 REVORA AI` → `04 Review Findings`).
- **Product Intelligence Matrix**: Showcases root cause analysis, evidence-backed call graphs, verified drop-in patches, and backward compatibility checks.
- **Accessibility & Motion Restraint**: Motion animations respect `prefers-reduced-motion` at the CSS and component levels, with high-contrast text ratios exceeding WCAG 2.2 AA standards.

---

## 10. The Intelligent Code Universe — Authentication & Identity Architecture

### 10.1 Layout Defect Resolution
The legacy authentication screen suffered from a layout defect where content was restricted to a narrow `max-w-md` (448px) column centered on the screen, creating unutilized empty space across high-resolution displays.

**Architectural Resolution:**
- **Split-Screen Grid Layout (`lg:grid-cols-2`)**: Fills 100% of viewport width and height across modern displays without cramped constraints.
- **Left Panel (Cosmic Brand Environment)**: Deep electric violet and indigo cosmos (`#0B0726` to `#251068`) with layered radial glows, floating glass PR cards (`PR #128`, `PR #132`, `PR #135`), interactive SQL injection vulnerability remediation preview (`Apply Fix` / `Revert Diff`), and animated glowing circuit branch connections to `Resolved ✓` state.
- **Right Panel (Focused Authentication)**: Deep midnight canvas (`#090A0E`) with high-contrast inputs (`#14121E`), large white "Sign in with GitHub" CTA with filled Octocat mark, password visibility toggle, forgot password recovery dialog, seamless Sign In / Sign Up mode switcher, and instant Demo Workspace mode.
- **Mobile Adaptability**: On mobile and tablet screens, the layout collapses gracefully into a clean, single-column authentication experience with a compact brand bar and full touch accessibility.
- **Zero Execution Sandbox Guarantee**: Communicates untrusted code safety invariants prominently on the auth surface.
