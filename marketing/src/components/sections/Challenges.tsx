import { motion } from "motion/react";
import { Clock, GitMerge, GitPullRequest, Layers, ShieldAlert, Shuffle, Timer } from "lucide-react";
import { DURATION, EASE_OUT, fadeUp, inView, stagger } from "../../lib/motion";
import { SectionShell } from "../ui/SectionShell";

const CHALLENGES = [
  { icon: Layers, title: "Increasing PR complexity", body: "Changes span more files, services and dependencies than one reviewer can hold in mind." },
  { icon: Clock, title: "Time-consuming manual reviews", body: "Careful line-by-line review competes with feature work for the same engineering hours." },
  { icon: ShieldAlert, title: "Hidden security vulnerabilities", body: "Injection, exposed secrets and unsafe patterns are easy to miss inside a large diff." },
  { icon: Shuffle, title: "Inconsistent review quality", body: "What gets caught depends on who reviews, how busy they are and what they know." },
  { icon: Timer, title: "Delayed workflows", body: "Pull requests wait in the queue while context fades and merge conflicts build up." },
];

// Five paths that converge on the centre of a 1000×120 canvas.
const PATHS = [100, 300, 500, 700, 900].map((x) => `M ${x} 0 C ${x} 60, 500 50, 500 120`);

export default function Challenges() {
  return (
    <SectionShell
      id="challenges"
      index="02"
      eyebrow="The problem"
      title="Code moves fast. Risks move faster."
      intro="Teams ship more code than ever, but review capacity has not kept pace. The gaps show up in the same five places."
    >
      <motion.ul variants={stagger(0.08)} {...inView} data-reveal className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {CHALLENGES.map(({ icon: Icon, title, body }) => (
          <motion.li
            key={title}
            variants={fadeUp}
            data-reveal
            className="rounded-[16px] border border-line bg-surface p-5 transition-colors duration-200 hover:border-line-strong"
          >
            <Icon aria-hidden="true" className="size-5 text-brand" />
            <h3 className="mt-4 text-base font-semibold text-text-primary">{title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-text-secondary">{body}</p>
          </motion.li>
        ))}
      </motion.ul>

      <svg aria-hidden="true" viewBox="0 0 1000 120" preserveAspectRatio="none" className="hidden h-24 w-full lg:block">
        {PATHS.map((d, i) => (
          <motion.path
            key={d}
            d={d}
            fill="none"
            stroke="var(--color-line-strong)"
            strokeWidth="1.5"
            vectorEffect="non-scaling-stroke"
            initial={{ pathLength: 0, opacity: 0 }}
            whileInView={{ pathLength: 1, opacity: 1 }}
            viewport={{ once: true, amount: 0.5 }}
            transition={{ duration: 0.7, ease: EASE_OUT, delay: 0.3 + i * 0.08 }}
          />
        ))}
      </svg>

      <motion.div
        initial={{ opacity: 0, y: 16 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.5 }}
        transition={{ duration: DURATION.section, ease: EASE_OUT, delay: 0.5 }}
        data-reveal
        className="mx-auto mt-8 max-w-xl rounded-[16px] border border-line bg-surface-subtle p-4 lg:mt-0"
      >
        <p className="text-center font-label text-xs uppercase tracking-wider text-text-muted">Your engineering workflow</p>
        <ol className="mt-3 flex items-center justify-between gap-2 text-sm">
          {[
            { icon: GitPullRequest, label: "PR opened" },
            { icon: Clock, label: "Waiting for review" },
            { icon: GitMerge, label: "Merge" },
          ].map(({ icon: Icon, label }, i) => (
            <li key={label} className="flex flex-1 items-center gap-2">
              {i > 0 && <span aria-hidden="true" className="h-px flex-1 bg-line-strong" />}
              <span className="inline-flex items-center gap-1.5 rounded-full sm:whitespace-nowrap bg-surface-raised px-2.5 py-1 text-xs text-text-secondary sm:text-sm">
                <Icon aria-hidden="true" className="size-3.5 text-text-muted" />
                {label}
              </span>
            </li>
          ))}
        </ol>
      </motion.div>
    </SectionShell>
  );
}
