import { useRef, useState, type KeyboardEvent } from "react";
import { AnimatePresence, motion } from "motion/react";
import { BookOpen, Code2, Gauge, ShieldCheck, UserCheck, Wrench } from "lucide-react";
import { DURATION, EASE_OUT, fadeUp, inView, stagger } from "../../lib/motion";
import { SectionShell } from "../ui/SectionShell";
import { SeverityBadge } from "../ui/SeverityBadge";

type DiffLine = { kind: "ctx" | "del" | "add"; code: string; flagged?: boolean };

const VIEWS: Record<"issue" | "fix", { label: string; lines: DiffLine[] }> = {
  issue: {
    label: "Issue",
    lines: [
      { kind: "ctx", code: "def find_user(email: str):" },
      { kind: "add", code: '    sql = f"SELECT * FROM users WHERE email = \'{email}\'"', flagged: true },
      { kind: "add", code: "    return db.execute(sql).first()", flagged: true },
    ],
  },
  fix: {
    label: "Suggested fix",
    lines: [
      { kind: "ctx", code: "def find_user(email: str):" },
      { kind: "del", code: '    sql = f"SELECT * FROM users WHERE email = \'{email}\'"' },
      { kind: "del", code: "    return db.execute(sql).first()" },
      { kind: "add", code: '    sql = text("SELECT * FROM users WHERE email = :email")' },
      { kind: "add", code: '    return db.execute(sql, {"email": email}).first()' },
    ],
  },
};
const TABS = ["issue", "fix"] as const;

const CAPABILITIES = [
  { icon: ShieldCheck, title: "Vulnerability detection", body: "Static scanners and AI review look for injection, exposed secrets, unsafe deserialization and more." },
  { icon: Gauge, title: "Severity classification", body: "Every finding is labelled critical, high, medium, low or info so you can triage quickly." },
  { icon: Code2, title: "Code-level findings", body: "Findings point to the exact changed lines, and references outside the diff are discarded." },
  { icon: BookOpen, title: "Contextual explanations", body: "Each finding explains why the code is risky in the context of your change." },
  { icon: Wrench, title: "Suggested remediation", body: "Where possible, a concrete code suggestion shows how to resolve the issue." },
  { icon: UserCheck, title: "Human-reviewed fixes", body: "Proposed fixes need explicit approval from your team before they are applied." },
];

const LINE_STYLES = { ctx: "", del: "bg-critical-soft/60", add: "bg-success-soft/60" };
const LINE_SIGNS = { ctx: " ", del: "-", add: "+" };

export default function Findings() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("issue");
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (e: KeyboardEvent) => {
    const i = TABS.indexOf(tab);
    const next = { ArrowRight: (i + 1) % TABS.length, ArrowLeft: (i - 1 + TABS.length) % TABS.length, Home: 0, End: TABS.length - 1 }[e.key] ?? -1;
    if (next < 0) return;
    e.preventDefault();
    setTab(TABS[next]);
    tabRefs.current[next]?.focus();
  };

  return (
    <SectionShell
      id="security"
      index="04"
      eyebrow="Security analysis"
      title="Find the risks hiding in your code."
      intro="REVORA separates what is wrong from how to fix it, so reviewers can understand the risk before accepting any change."
    >
      <div className="mt-14 grid gap-10 lg:grid-cols-[1.15fr_1fr] lg:gap-12">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: DURATION.section, ease: EASE_OUT }}
          data-reveal
          className="min-w-0 overflow-hidden rounded-[20px] border border-line bg-surface"
        >
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-line px-4 py-3 sm:px-5">
            <SeverityBadge severity="critical" />
            <span className="font-label text-xs text-text-muted">Security · SQL injection</span>
            <span className="ml-auto font-mono text-xs text-text-muted">users/repository.py</span>
          </div>

          <div role="tablist" aria-label="Finding view" className="flex gap-1 border-b border-line px-3 pt-2 sm:px-4" onKeyDown={onKeyDown}>
            {TABS.map((key, i) => (
              <button
                key={key}
                ref={(el) => {
                  tabRefs.current[i] = el;
                }}
                id={`finding-tab-${key}`}
                role="tab"
                type="button"
                aria-selected={tab === key}
                aria-controls="finding-panel"
                tabIndex={tab === key ? 0 : -1}
                onClick={() => setTab(key)}
                className={`relative px-3 py-2 text-sm font-medium transition-colors duration-150 ${
                  tab === key ? "text-text-primary" : "text-text-muted hover:text-text-secondary"
                }`}
              >
                {VIEWS[key].label}
                {tab === key && <motion.span layoutId="finding-tab-underline" className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-brand" />}
              </button>
            ))}
          </div>

          <div id="finding-panel" role="tabpanel" aria-labelledby={`finding-tab-${tab}`} className="min-h-[15rem]">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={tab}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: DURATION.ui, ease: EASE_OUT }}
              >
                {/* Focusable so keyboard users can scroll long lines; also the panel's tab stop. */}
                <div role="region" aria-label="Code diff" tabIndex={0} className="overflow-x-auto">
                  <pre className="min-w-max py-2 font-mono text-[12px] leading-6 sm:text-[13px]">
                    {VIEWS[tab].lines.map((line, i) => (
                      <code key={`${tab}-${i}`} className={`flex pr-4 ${line.flagged ? "bg-critical-soft/70" : LINE_STYLES[line.kind]}`}>
                        <span aria-hidden="true" className="w-10 shrink-0 select-none pr-3 text-right text-text-muted">{i + 21}</span>
                        <span
                          aria-hidden="true"
                          className={`w-4 shrink-0 select-none ${line.kind === "del" ? "text-critical" : line.kind === "add" ? "text-success" : "text-text-muted"}`}
                        >
                          {LINE_SIGNS[line.kind]}
                        </span>
                        <span className="text-text-primary">{line.code}</span>
                      </code>
                    ))}
                  </pre>
                </div>
                <p className="border-t border-line px-4 py-4 text-sm leading-relaxed text-text-secondary sm:px-5">
                  {tab === "issue" ? (
                    <>
                      <span className="font-medium text-text-primary">Why this matters: </span>
                      <code className="font-mono text-[13px] text-text-primary">email</code> is interpolated straight into the SQL string, so a
                      crafted value can change the query.
                    </>
                  ) : (
                    <>
                      <span className="font-medium text-text-primary">Pending human approval. </span>
                      The query is parameterised so the value is sent separately from the SQL. Nothing is applied until a reviewer approves it.
                    </>
                  )}
                </p>
              </motion.div>
            </AnimatePresence>
          </div>
        </motion.div>

        <motion.ul variants={stagger(0.06)} {...inView} data-reveal className="grid gap-x-6 gap-y-6 sm:grid-cols-2">
          {CAPABILITIES.map(({ icon: Icon, title, body }) => (
            <motion.li key={title} variants={fadeUp} data-reveal>
              <Icon aria-hidden="true" className="size-5 text-brand" />
              <h3 className="mt-3 text-sm font-semibold text-text-primary">{title}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-text-secondary">{body}</p>
            </motion.li>
          ))}
        </motion.ul>
      </div>
    </SectionShell>
  );
}
