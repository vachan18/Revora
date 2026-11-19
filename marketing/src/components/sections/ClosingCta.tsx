import { MotionConfig, motion } from "motion/react";
import { ArrowRight } from "lucide-react";
import { fadeUp, inView, stagger } from "../../lib/motion";
import { GET_STARTED_URL } from "../../lib/site";

export default function ClosingCta() {
  return (
    <MotionConfig reducedMotion="user">
      <section aria-labelledby="closing-title" className="relative isolate px-4 py-24 sm:px-6 md:py-32">
        <div aria-hidden="true" className="ambient-light absolute inset-0 -z-10" />
        <motion.div variants={stagger(0.1)} {...inView} data-reveal className="mx-auto max-w-3xl text-center">
          <motion.p variants={fadeUp} data-reveal className="font-label text-xs uppercase tracking-wider text-text-muted">
            08 / Get started
          </motion.p>
          <motion.h2
            variants={fadeUp}
            data-reveal
            id="closing-title"
            className="mt-4 text-4xl font-semibold leading-tight tracking-tight text-balance text-text-primary sm:text-5xl"
          >
            Ship better code. <span className="text-brand-strong">With greater confidence.</span>
          </motion.h2>
          <motion.p variants={fadeUp} data-reveal className="mx-auto mt-5 max-w-xl text-base leading-relaxed text-text-secondary sm:text-lg">
            Bring intelligent code review and security analysis into your engineering workflow.
          </motion.p>
          <motion.div variants={fadeUp} data-reveal className="mt-9">
            <a
              href={GET_STARTED_URL}
              className="group inline-flex h-12 items-center justify-center gap-2 rounded-full bg-brand px-7 text-sm font-semibold text-brand-contrast transition-colors duration-150 hover:bg-brand-hover active:scale-[0.98]"
            >
              Get Started
              <ArrowRight aria-hidden="true" className="size-4 transition-transform duration-150 group-hover:translate-x-0.5" />
            </a>
          </motion.div>
        </motion.div>
      </section>
    </MotionConfig>
  );
}
