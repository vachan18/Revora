# REVORA marketing site

The public homepage for REVORA, built with Astro, React islands, Tailwind CSS 4 and `motion`. It lives apart from the product app in `../frontend`.

## Commands

Run from `marketing/`:

| Command           | Action                                      |
| :---------------- | :------------------------------------------ |
| `npm install`     | Install dependencies                        |
| `npm run dev`     | Start the dev server at `localhost:4321`    |
| `npm run build`   | Build the static site to `./dist/`          |
| `npm run preview` | Serve the production build locally          |

## Configuration

| Variable         | Default                 | Used for                                         |
| :--------------- | :---------------------- | :----------------------------------------------- |
| `PUBLIC_APP_URL` | `http://localhost:5173` | The product app; "Get Started" links to `/auth`. |

Set it at build time, for example `PUBLIC_APP_URL=https://app.example.com npm run build`.

## Structure

```text
src/
├── components/
│   ├── Header.astro, Footer.astro   # static, no JavaScript needed
│   ├── ScrollProgress.tsx
│   ├── hero/                        # hero product preview
│   ├── sections/                    # one file per homepage section (01–08)
│   └── ui/                          # SectionShell, SeverityBadge
├── lib/
│   ├── motion.ts                    # shared durations, easing and variants
│   └── site.ts                      # URLs and navigation links
├── layouts/Layout.astro
├── pages/index.astro
└── styles/global.css                # design tokens (matches the product app)
```

## Content rules

- Describe only what REVORA does today. No invented metrics, customers, testimonials or security guarantees.
- Example data (the Insights section) must stay labelled as illustrative.
- Motion uses the variants in `src/lib/motion.ts`, animates transform and opacity, and respects `prefers-reduced-motion`. Animated elements carry `data-reveal` so the page stays readable without JavaScript.
