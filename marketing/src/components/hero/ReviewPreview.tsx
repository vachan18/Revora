import { useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Check, GitPullRequest, Sparkles } from "lucide-react";
import { DURATION, EASE_OUT } from "../../lib/motion";
import { SeverityBadge, type Severity } from "../ui/SeverityBadge";

type Line = { n: number; kind: "ctx" | "add"; code: string; finding?: number };

const DIFF: Line[] = [
  { n: 12, kind: "ctx", code: "def refresh_session(request):" },
  { n: 13, kind: "ctx", code: '    token = request.headers.get("X-Refresh-Token")' },
  { n: 14, kind: "add", code: "    query = f\"SELECT * FROM sessions WHERE token = '{token}'\"", finding: 1 },
  { n: 15, kind: "add", code: "    session = db.execute(query).first()" },
  { n: 16, kind: "add", code: "    if session.expires_at < now():", finding: 2 },
  { n: 17, kind: "add", code: "        raise SessionExpired()" },
  { n: 18, kind: "ctx", code: "    return issue_token(session.user_id)" },
];

const FINDINGS: { id: number; severity: Severity; category: string; title: string; line: number }[] = [
  { id: 1, severity: "critical", category: "Security", title: "SQL query is built from a request header", line: 14 },
  { id: 2, severity: "medium", category: "Bug", title: "session may be None before the expiry check", line: 16 },
];

const STAGES = ["Diff parsed", "Static analysis", "AI review", "Findings validated"];
const FINAL_STEP = STAGES.length + FINDINGS.length;

export default function ReviewPreview() {
  const reduceMotion = useReducedMotion();
  const [step, setStep] = useState(0);

  useEffect(() => {
    if (reduceMotion) {
      setStep(FINAL_STEP);
      return;
    }
    const timer = setInterval(() => {
      setStep((s) => {
        if (s >= FINAL_STEP) clearInterval(timer);
        return Math.min(s + 1, FINAL_STEP);
      });
    }, 700);
    return () => clearInterval(timer);
  }, [reduceMotion]);

  const stagesDone = Math.min(step, STAGES.length);
  const scanning = step > 0 && step <= STAGES.length;
  const visibleFindings = FINDINGS.slice(0, Math.max(0, step - STAGES.length));
  const done = step >= FINAL_STEP;

  return (
    <motion.figure
      initial={{ opacity: 0, y: 24 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: DURATION.section, ease: EASE_OUT, delay: 0.25 }}
      data-reveal
      aria-label="Example: REVORA reviewing a pull request"
      className="min-w-0 overflow-hidden rounded-[20px] border border-line bg-surface shadow-[0_24px_60px_-30px_rgb(0_0_0/0.8)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-center gap-2.5">
          <GitPullRequest aria-hidden="true" className="size-4 shrink-0 text-success" />
          <p className="truncate text-sm font-medium text-text-primary">
            Add session refresh endpoint <span className="font-mono text-text-muted">#142</span>
          </p>
        </div>
        <p role="status" className="flex items-center gap-2 font-label text-xs text-text-secondary">
          <span aria-hidden="true" className={`size-2 rounded-full ${done ? "bg-success" : "animate-pulse bg-brand"}`} />
          {done ? `Review ready · ${FINDINGS.length} findings` : "Reviewing…"}
        </p>
      </div>

      {/* Pipeline stage indicators, connected by a progress line */}
      <ol className="flex flex-wrap items-center gap-x-2 gap-y-2 border-b border-line px-4 py-3 sm:px-5" aria-label="Review stages">
        {STAGES.map((label, i) => {
          const complete = i < stagesDone;
          return (
            <li key={label} className="flex items-center gap-2">
              {i > 0 && <span aria-hidden="true" className={`h-px w-3 sm:w-5 ${complete ? "bg-brand" : "bg-line"}`} />}
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2 py-1 font-label text-[11px] transition-colors duration-200 ${
                  complete ? "bg-brand-soft text-brand-hover" : "bg-surface-subtle text-text-muted"
                }`}
              >
                {label === "AI review" ? (
                  <Sparkles aria-hidden="true" className="size-3" />
                ) : (
                  <Check aria-hidden="true" className={`size-3 ${complete ? "" : "opacity-40"}`} />
                )}
                {label}
                <span className="sr-only">{complete ? "(complete)" : "(pending)"}</span>
              </span>
            </li>
          );
        })}
      </ol>

      <div className="relative overflow-hidden">
        <p className="border-b border-line bg-surface-subtle px-4 py-2 font-mono text-xs text-text-muted sm:px-5">api/auth/session.py</p>
        <div className="overflow-x-auto">
          <pre className="min-w-max py-2 font-mono text-[12px] leading-6 sm:text-[13px]">
            {DIFF.map((line, i) => {
              const flagged = line.finding !== undefined && visibleFindings.some((f) => f.id === line.finding);
              return (
                <motion.code
                  key={line.n}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: DURATION.standard, ease: EASE_OUT, delay: 0.45 + i * 0.09 }}
                  data-reveal
                  className={`flex pr-4 transition-colors duration-300 ${
                    flagged ? "bg-critical-soft/70" : line.kind === "add" ? "bg-success-soft/40" : ""
                  }`}
                >
                  <span aria-hidden="true" className="w-10 shrink-0 select-none pr-3 text-right text-text-muted">{line.n}</span>
                  <span aria-hidden="true" className={`w-4 shrink-0 select-none ${line.kind === "add" ? "text-success" : "text-text-muted"}`}>
                    {line.kind === "add" ? "+" : " "}
                  </span>
                  <span className="text-text-primary">{line.code}</span>
                  {flagged && (
                    <span className="ml-3 rounded bg-critical/15 px-1.5 font-label text-[10px] leading-6 text-critical">finding {line.finding}</span>
                  )}
                </motion.code>
              );
            })}
          </pre>
        </div>
        {scanning && (
          <motion.div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 top-8 bottom-0 border-b border-brand/70 bg-gradient-to-b from-transparent to-brand/10"
            initial={{ y: "-100%" }}
            animate={{ y: "0%" }}
            transition={{ duration: 1.4, ease: "linear", repeat: Infinity }}
          />
        )}
      </div>

      <ul className="min-h-[7.5rem] space-y-2 border-t border-line p-4 sm:p-5" aria-label="Findings" aria-live="polite">
        <AnimatePresence initial={false}>
          {visibleFindings.map((f) => (
            <motion.li
              key={f.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: DURATION.standard, ease: EASE_OUT }}
              className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-[10px] border border-line bg-surface-raised px-3 py-2.5"
            >
              <SeverityBadge severity={f.severity} />
              <span className="font-label text-xs text-text-muted">{f.category}</span>
              <span className="min-w-0 flex-1 text-sm text-text-primary">{f.title}</span>
              <span className="font-mono text-xs text-text-muted">L{f.line}</span>
            </motion.li>
          ))}
        </AnimatePresence>
        {visibleFindings.length === 0 && <li className="py-2 text-sm text-text-muted">Findings appear here as the review completes.</li>}
      </ul>
      <figcaption className="sr-only">
        Illustrative example. REVORA parses the diff, runs static analysis and an AI review, validates findings, then reports a critical
        SQL injection risk on line 14 and a possible None dereference on line 16.
      </figcaption>
    </motion.figure>
  );
}
