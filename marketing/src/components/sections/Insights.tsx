import { motion } from "motion/react";
import { Activity, FolderGit2, GitPullRequest, Hourglass, SearchCheck, Timer } from "lucide-react";
import { DURATION, EASE_OUT, fadeUp, inView, stagger } from "../../lib/motion";
import { SectionShell } from "../ui/SectionShell";

// Illustrative values only, labelled as such in the UI. Metric types mirror the product's analytics API.
const STATS = [
  { icon: GitPullRequest, label: "Reviews", value: "128" },
  { icon: SearchCheck, label: "Findings", value: "342" },
  { icon: Hourglass, label: "Pending reviews", value: "4" },
  { icon: FolderGit2, label: "Active repositories", value: "9" },
  { icon: Timer, label: "Avg review duration", value: "48s" },
];

const SEVERITIES = [
  { label: "Critical", count: 6, bar: "bg-critical" },
  { label: "High", count: 29, bar: "bg-high" },
  { label: "Medium", count: 87, bar: "bg-medium" },
  { label: "Low", count: 142, bar: "bg-low" },
  { label: "Info", count: 78, bar: "bg-info" },
];

const CATEGORIES = [
  { label: "Security", share: 34 },
  { label: "Code quality", share: 31 },
  { label: "Performance", share: 19 },
  { label: "Architecture", share: 16 },
];

// Weekly findings, oldest first, plotted on a 280×80 canvas.
const TREND = [58, 64, 52, 49, 55, 41, 38, 33];
const TREND_POINTS = TREND.map((v, i) => `${(i / (TREND.length - 1)) * 280},${80 - (v / 70) * 80}`).join(" ");

const MAX_SEVERITY = Math.max(...SEVERITIES.map((s) => s.count));

const bar = {
  hidden: { scaleX: 0 },
  visible: { scaleX: 1, transition: { duration: DURATION.section, ease: EASE_OUT } },
};

export default function Insights() {
  return (
    <SectionShell
      id="insights"
      index="06"
      eyebrow="Insights"
      title="Understand the health of your codebase."
      intro="Review activity, finding severity and category trends across your repositories, in one workspace view."
    >
      <motion.div
        variants={stagger(0.08)}
        {...inView}
        data-reveal
        className="mt-14 rounded-[20px] border border-line bg-surface p-4 sm:p-6"
        role="figure"
        aria-label="Example analytics workspace with illustrative data"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="flex items-center gap-2 text-sm font-semibold text-text-primary">
            <Activity aria-hidden="true" className="size-4 text-brand" />
            Workspace overview
          </p>
          <p className="rounded-full border border-line px-2.5 py-0.5 font-label text-xs text-text-muted">Example workspace · illustrative data</p>
        </div>

        <ul className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {STATS.map(({ icon: Icon, label, value }) => (
            <motion.li key={label} variants={fadeUp} data-reveal className="rounded-[14px] border border-line bg-surface-subtle p-4">
              <Icon aria-hidden="true" className="size-4 text-text-muted" />
              <p className="mt-3 font-mono text-2xl font-semibold text-text-primary">{value}</p>
              <p className="mt-1 text-xs text-text-secondary">{label}</p>
            </motion.li>
          ))}
        </ul>

        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <motion.div variants={fadeUp} data-reveal className="rounded-[14px] border border-line bg-surface-subtle p-4">
            <h3 className="text-sm font-semibold text-text-primary">Findings by severity</h3>
            <ul className="mt-4 space-y-3">
              {SEVERITIES.map(({ label, count, bar: color }) => (
                <li key={label} className="grid grid-cols-[4.5rem_1fr_2.5rem] items-center gap-3 text-xs">
                  <span className="text-text-secondary">{label}</span>
                  <span className="h-2 overflow-hidden rounded-full bg-surface-raised">
                    <motion.span
                      variants={bar}
                      data-reveal
                      className={`block h-full origin-left rounded-full ${color}`}
                      style={{ width: `${(count / MAX_SEVERITY) * 100}%` }}
                    />
                  </span>
                  <span className="text-right font-mono text-text-primary">{count}</span>
                </li>
              ))}
            </ul>
          </motion.div>

          <motion.div variants={fadeUp} data-reveal className="rounded-[14px] border border-line bg-surface-subtle p-4">
            <h3 className="text-sm font-semibold text-text-primary">Findings by category</h3>
            <ul className="mt-4 space-y-3">
              {CATEGORIES.map(({ label, share }) => (
                <li key={label} className="text-xs">
                  <div className="flex justify-between">
                    <span className="text-text-secondary">{label}</span>
                    <span className="font-mono text-text-primary">{share}%</span>
                  </div>
                  <span className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-surface-raised">
                    <motion.span variants={bar} data-reveal className="block h-full origin-left rounded-full bg-brand" style={{ width: `${share}%` }} />
                  </span>
                </li>
              ))}
            </ul>
          </motion.div>

          <motion.div variants={fadeUp} data-reveal className="rounded-[14px] border border-line bg-surface-subtle p-4">
            <h3 className="text-sm font-semibold text-text-primary">Findings per week</h3>
            <p className="mt-1 text-xs text-text-secondary">Last 8 weeks, trending down from 58 to 33.</p>
            <svg aria-hidden="true" viewBox="0 0 280 80" preserveAspectRatio="none" className="mt-4 h-24 w-full overflow-visible">
              <motion.polyline
                points={TREND_POINTS}
                fill="none"
                stroke="var(--color-accent-mint)"
                strokeWidth="2"
                strokeLinejoin="round"
                strokeLinecap="round"
                vectorEffect="non-scaling-stroke"
                initial={{ pathLength: 0 }}
                whileInView={{ pathLength: 1 }}
                viewport={{ once: true }}
                transition={{ duration: 1, ease: EASE_OUT, delay: 0.3 }}
              />
            </svg>
          </motion.div>
        </div>
      </motion.div>
    </SectionShell>
  );
}
