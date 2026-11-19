import { motion } from "motion/react";
import { Bug, Gauge, GitBranch, ListChecks, MessageSquareText, Repeat, Shield, Sparkles } from "lucide-react";
import { DURATION, EASE_OUT, fadeUp, inView, stagger } from "../../lib/motion";
import { SectionShell } from "../ui/SectionShell";

const AGENTS = [
  { icon: Bug, name: "Bug", focus: "Logic defects, unhandled exceptions, boundary conditions and null dereferences." },
  { icon: Shield, name: "Security", focus: "OWASP Top 10 risks, injection, XSS, exposed secrets and unsafe deserialization." },
  { icon: Gauge, name: "Performance", focus: "Inefficient loops, N+1 queries and memory leaks." },
  { icon: Sparkles, name: "Quality", focus: "Architecture smells, duplication and maintainability." },
];

function Connector() {
  return (
    <div aria-hidden="true" className="flex justify-center py-1">
      <motion.span
        className="h-10 w-px origin-top bg-gradient-to-b from-line-strong to-brand/60"
        initial={{ scaleY: 0 }}
        whileInView={{ scaleY: 1 }}
        viewport={{ once: true }}
        transition={{ duration: DURATION.standard, ease: EASE_OUT }}
      />
    </div>
  );
}

function Stage({ icon: Icon, title, body }: { icon: typeof Bug; title: string; body: string }) {
  return (
    <motion.div
      variants={fadeUp}
      data-reveal
      className="mx-auto flex max-w-xl items-start gap-4 rounded-[16px] border border-line bg-surface p-5"
    >
      <span className="grid size-10 shrink-0 place-items-center rounded-full bg-brand-soft text-brand-hover">
        <Icon aria-hidden="true" className="size-5" />
      </span>
      <div>
        <h3 className="text-base font-semibold text-text-primary">{title}</h3>
        <p className="mt-1 text-sm leading-relaxed text-text-secondary">{body}</p>
      </div>
    </motion.div>
  );
}

export default function Agents() {
  return (
    <SectionShell
      id="agents"
      index="05"
      eyebrow="Review engine"
      title="Multiple perspectives. One intelligent review."
      intro="An orchestrator reviews each change through four specialised perspectives, then validates and merges the results into a single review."
      centered
    >
      <motion.div variants={stagger(0.12)} {...inView} data-reveal className="mt-14">
        <Stage icon={GitBranch} title="Review orchestration" body="Builds bounded context from the diff and directs the review across each specialised perspective." />
        <Connector />

        <motion.ul variants={stagger(0.08)} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Specialised review agents">
          {AGENTS.map(({ icon: Icon, name, focus }) => (
            <motion.li
              key={name}
              variants={fadeUp}
              data-reveal
              className="rounded-[16px] border border-line bg-surface-subtle p-5 transition-colors duration-200 hover:border-brand/60"
            >
              <div className="flex items-center gap-2">
                <Icon aria-hidden="true" className="size-4 text-brand" />
                <h3 className="text-sm font-semibold text-text-primary">{name} agent</h3>
              </div>
              <p className="mt-2 text-sm leading-relaxed text-text-secondary">{focus}</p>
            </motion.li>
          ))}
        </motion.ul>
        <motion.p variants={fadeUp} data-reveal className="mx-auto mt-4 max-w-xl text-center text-xs leading-relaxed text-text-muted">
          Agents are applied through one unified review by default, and can run concurrently when a deeper review is requested.
        </motion.p>

        <Connector />
        <Stage
          icon={ListChecks}
          title="Validation & de-duplication"
          body="Line references are checked against the actual changes, overlapping findings are merged, and results below your thresholds are filtered out."
        />
        <Connector />
        <Stage icon={MessageSquareText} title="Consolidated review" body="One prioritised set of findings and recommendations, posted to the pull request." />
      </motion.div>

      <motion.p
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true }}
        transition={{ duration: DURATION.standard }}
        data-reveal
        className="mx-auto mt-10 flex max-w-xl items-start gap-3 rounded-[12px] border border-line px-4 py-3 text-sm text-text-secondary"
      >
        <Repeat aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-mint" />
        <span>
          Works with Anthropic, OpenAI, Gemini, Groq or a local Ollama model, with automatic failover between configured providers.
        </span>
      </motion.p>
    </SectionShell>
  );
}
