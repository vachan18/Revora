# REVORA — Frontend Application

Modern, high-performance web dashboard for the REVORA GitHub Pull Request Review & Security Intelligence Platform, built with React 19, TypeScript, Vite 8, and Tailwind CSS v4.

---

## Features

- **Review Detail & Diff Viewer**: Side-by-side and unified diff visualization with syntax highlighting, inline finding comments, and AI fix proposals.
- **Developer Intelligence & Analytics**: Interactive charts showing review turnaround time, recurring vulnerability trends, and model agreement metrics.
- **Repository Management**: Monitored repository configuration, review policy customization, and GitHub App installation status.
- **Security & Finding Management**: Triage and filter security vulnerabilities, false-positive labeling, and human approval controls for proposed code fixes.
- **Electric Violet & Midnight Design**: Professional dark-themed UI built with Tailwind CSS and Lucide icons.

---

## Quick Start (Local Development)

```bash
# 1. Install dependencies
npm ci

# 2. Start Vite development server
npm run dev -- --host 127.0.0.1 --port 5173
```

Dashboard is accessible at:
`http://127.0.0.1:5173`

---

## Testing, Linting & Building

```bash
# Run unit and integration tests (Vitest)
npm test

# Run code linter (Oxlint)
npm run lint

# Production build check
npm run build
```
