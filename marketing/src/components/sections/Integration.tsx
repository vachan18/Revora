import { motion } from "motion/react";
import { ArrowRight, CircleCheck, GitPullRequest, MessageSquareCode, ScanSearch, Webhook } from "lucide-react";
import { DURATION, EASE_OUT, fadeUp, inView, stagger } from "../../lib/motion";
import { SectionShell } from "../ui/SectionShell";
import { SeverityBadge } from "../ui/SeverityBadge";

const FLOW = [
  { icon: GitPullRequest, title: "GitHub", body: "A pull request is opened, updated or reopened." },
  { icon: Webhook, title: "REVORA", body: "The GitHub App receives the event and queues a review." },
  { icon: ScanSearch, title: "Analysis", body: "Static scanners and AI review run on the changed code." },
  { icon: MessageSquareCode, title: "Review feedback", body: "Findings return to the pull request where your team works." },
];

export default function Integration() {
  return (
    <SectionShell
      id="workflow"
      index="07"
      eyebrow="Integration"
      title="Fits naturally into the workflow you already use."
      intro="Install the GitHub App on the repositories you choose. Reviews arrive as pull request comments and a status check, with no new tool for your team to learn."
    >
      <motion.ol variants={stagger(0.1)} {...inView} data-reveal className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {FLOW.map(({ icon: Icon, title, body }, i) => (
          <motion.li key={title} variants={fadeUp} data-reveal className="relative rounded-[16px] border border-line bg-surface p-5">
            <div className="flex items-center gap-3">
              <span className="grid size-9 place-items-center rounded-full bg-brand-soft text-brand-hover">
                <Icon aria-hidden="true" className="size-4" />
              </span>
              <h3 className="text-base font-semibold text-text-primary">{title}</h3>
            </div>
            <p className="mt-3 text-sm leading-relaxed text-text-secondary">{body}</p>
            {i < FLOW.length - 1 && (
              <ArrowRight
                aria-hidden="true"
                className="absolute top-1/2 -right-3.5 z-10 hidden size-5 -translate-y-1/2 rounded-full bg-bg p-0.5 text-text-muted lg:block"
              />
            )}
          </motion.li>
        ))}
      </motion.ol>

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.3 }}
        transition={{ duration: DURATION.section, ease: EASE_OUT }}
        data-reveal
        role="figure"
        aria-label="Example: a REVORA review comment on a pull request"
        className="mx-auto mt-12 max-w-3xl overflow-hidden rounded-[20px] border border-line bg-surface"
      >
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line px-4 py-3 sm:px-5">
          <span className="grid size-6 place-items-center rounded-full bg-brand-soft font-label text-[11px] font-semibold text-brand-hover">R</span>
          <span className="text-sm font-semibold text-text-primary">revora</span>
          <span className="text-sm text-text-muted">commented on</span>
          <span className="font-mono text-xs text-text-secondary">api/payments/webhooks.py</span>
        </div>

        <div className="space-y-3 px-4 py-4 sm:px-5">
          <div className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity="high" />
            <span className="font-label text-xs text-text-muted">Security · line 31</span>
          </div>
          <p className="text-sm leading-relaxed text-text-secondary">
            The webhook signature is compared with <code className="font-mono text-[13px] text-text-primary">==</code>, which can leak timing
            information. Use a constant-time comparison.
          </p>
          <div className="overflow-hidden rounded-[12px] border border-line">
            <p className="border-b border-line bg-surface-subtle px-3 py-1.5 font-label text-xs text-text-muted">Suggested change</p>
            <pre className="overflow-x-auto py-1 font-mono text-[12px] leading-6 sm:text-[13px]">
              <code className="flex bg-critical-soft/60 pr-4">
                <span aria-hidden="true" className="w-6 shrink-0 select-none text-center text-critical">-</span>
                <span className="text-text-primary">if signature == expected:</span>
              </code>
              <code className="flex bg-success-soft/60 pr-4">
                <span aria-hidden="true" className="w-6 shrink-0 select-none text-center text-success">+</span>
                <span className="text-text-primary">if hmac.compare_digest(signature, expected):</span>
              </code>
            </pre>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 border-t border-line bg-surface-subtle px-4 py-3 text-sm sm:px-5">
          <CircleCheck aria-hidden="true" className="size-4 text-success" />
          <span className="font-mono text-xs text-text-primary">revora/security-review</span>
          <span className="text-xs text-text-muted">· Review completed with 1 finding</span>
        </div>
      </motion.div>
    </SectionShell>
  );
}
