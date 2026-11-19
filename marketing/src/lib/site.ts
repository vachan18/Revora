// Product app origin. Set PUBLIC_APP_URL at build time for deployed environments.
export const APP_URL = (import.meta.env.PUBLIC_APP_URL ?? "http://localhost:5173").replace(/\/$/, "");
export const GET_STARTED_URL = `${APP_URL}/auth`;
export const GITHUB_URL = "https://github.com/vachan18/Revora";

export const NAV_LINKS = [
  { href: "#how-it-works", label: "How it works" },
  { href: "#security", label: "Security" },
  { href: "#agents", label: "Review engine" },
  { href: "#insights", label: "Insights" },
  { href: "#workflow", label: "Workflow" },
] as const;
