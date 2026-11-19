import { useEffect, useRef, useState } from "react";
import { motion, useInView, useReducedMotion } from "motion/react";
import { Brain, FileSearch, GitPullRequest, ListChecks, MessageSquareCode, ScanLine } from "lucide-react";
import { DURATION, EASE_OUT, fadeUp, inView, stagger } from "../../lib/motion";
import { SectionShell } from "../ui/SectionShell";

const STEPS = [
  { icon: GitPullRequest, title: "GitHub pull request", body: "Opening, updating or reopening a pull request triggers a review through the REVORA GitHub App." },
  { icon: FileSearch, title: "Repository & code analysis", body: "The diff is parsed, languages identified and changed hunks extracted, honouring your .revora.yml ignore rules." },
  { icon: ScanLine, title: "Static security & quality scanning", body: "Deterministic scanners such as Bandit, Ruff, ESLint and Semgrep, plus secret and dependency checks, run on the change." },
  { icon: Brain, title: "AI-powered contextual review", body: "A model reviews the change in context for bugs, security, performance and code quality." },
  { icon: ListChecks, title: "Finding validation & prioritisation", body: "Findings are checked against the changed lines, de-duplicated and filtered by your confidence and severity thresholds." },
  { icon: MessageSquareCode, title: "Actionable review recommendations", body: "Results return to the pull request as a summary, inline comments and suggested changes." },
];

export default function Pipeline() {
  const ref = useRef<HTMLOListElement>(null);
  const visible = useInView(ref, { amount: 0.4 });
  const reduceMotion = useReducedMotion();
  const [active, setActive] = useState(0);

  // Cycle the highlighted step only while the pipeline is on screen.
  useEffect(() => {
    if (!visible || reduceMotion) return;
    const timer = setInterval(() => setActive((a) => (a + 1) % STEPS.length), 1800);
    return () => clearInterval(timer);
  }, [visible, reduceMotion]);

  return (
    <SectionShell
      id="how-it-works"
      index="03"
      eyebrow="How it works"
      title="Every pull request. A deeper level of intelligence."
      intro="Each review moves through six stages, combining deterministic analysis with AI review before anything reaches your pull request."
    >
      <div className="relative mt-14">
        {/* Desktop connecting line with a travelling particle */}
        <div aria-hidden="true" className="absolute top-6 right-[8.33%] left-[8.33%] hidden h-px bg-line lg:block">
          <motion.div
            className="h-px origin-left bg-brand"
            initial={{ scaleX: 0 }}
            whileInView={{ scaleX: 1 }}
            viewport={{ once: true }}
            transition={{ duration: 1.2, ease: EASE_OUT, delay: 0.2 }}
          />
          {!reduceMotion && (
            // Full-width clipped track moved with `x` (a % of its own width) so only transform is animated.
            <span className="absolute inset-x-0 -top-[3px] h-[7px] overflow-hidden">
              <motion.span
                className="block h-full w-full"
                animate={{ x: ["0%", "100%"], opacity: [0, 1, 1, 0] }}
                transition={{ duration: 3.2, ease: "easeInOut", repeat: Infinity, repeatDelay: 0.6 }}
              >
                <span className="block size-[7px] rounded-full bg-brand-hover" />
              </motion.span>
            </span>
          )}
        </div>
        {/* Mobile vertical line */}
        <div aria-hidden="true" className="absolute top-6 bottom-6 left-6 w-px bg-line lg:hidden" />

        <motion.ol ref={ref} variants={stagger(0.1)} {...inView} data-reveal className="relative grid gap-8 lg:grid-cols-6 lg:gap-4">
          {STEPS.map(({ icon: Icon, title, body }, i) => {
            const isActive = i === active && !reduceMotion;
            return (
              <motion.li key={title} variants={fadeUp} data-reveal className="flex gap-4 lg:flex-col lg:items-center lg:text-center">
                <span
                  className={`relative z-10 grid size-12 shrink-0 place-items-center rounded-full border bg-bg transition-colors duration-300 ${
                    isActive ? "border-brand text-brand-hover" : "border-line-strong text-text-secondary"
                  }`}
                >
                  <Icon aria-hidden="true" className="size-5" />
                </span>
                <div className="min-w-0">
                  <p className="font-mono text-xs text-text-muted">{String(i + 1).padStart(2, "0")}</p>
                  <h3
                    className={`mt-1 text-sm font-semibold transition-colors duration-300 ${isActive ? "text-text-primary" : "text-text-primary/90"}`}
                  >
                    {title}
                  </h3>
                  <motion.p
                    className="mt-2 text-sm leading-relaxed text-text-secondary"
                    animate={{ opacity: isActive || reduceMotion ? 1 : 0.75 }}
                    transition={{ duration: DURATION.standard }}
                  >
                    {body}
                  </motion.p>
                </div>
              </motion.li>
            );
          })}
        </motion.ol>
      </div>
    </SectionShell>
  );
}
