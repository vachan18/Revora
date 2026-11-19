import { MotionConfig, motion } from "motion/react";
import { ArrowRight } from "lucide-react";
import { fadeUp, stagger } from "../../lib/motion";
import { GET_STARTED_URL } from "../../lib/site";
import ReviewPreview from "../hero/ReviewPreview";

export default function Hero() {
  return (
    <MotionConfig reducedMotion="user">
      <section aria-labelledby="hero-title" className="relative isolate px-4 pt-32 pb-20 sm:px-6 md:pt-40 md:pb-28">
        <div aria-hidden="true" className="ambient-light absolute inset-0 -z-10" />
        <div aria-hidden="true" className="grid-texture absolute inset-0 -z-10" />
        <div className="mx-auto grid max-w-6xl items-center gap-14 lg:grid-cols-[1.05fr_1fr] lg:gap-12">
          <motion.div variants={stagger(0.12, 0.05)} initial="hidden" animate="visible" data-reveal className="min-w-0">
            <motion.p
              variants={fadeUp}
              data-reveal
              className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 font-label text-xs text-text-secondary"
            >
              <span aria-hidden="true" className="size-1.5 rounded-full bg-accent-mint" />
              Code review and security analysis for GitHub
            </motion.p>
            <h1
              id="hero-title"
              className="mt-6 text-[2.5rem] font-semibold leading-[1.1] tracking-tight text-balance sm:text-5xl lg:text-[3.5rem]"
            >
              <motion.span variants={fadeUp} data-reveal className="block text-text-primary">
                AI that reviews.
              </motion.span>{" "}
              <motion.span variants={fadeUp} data-reveal className="block text-brand-strong">
                Intelligence that protects.
              </motion.span>
            </h1>
            <motion.p variants={fadeUp} data-reveal className="mt-6 max-w-xl text-base leading-relaxed text-text-secondary sm:text-lg">
              REVORA brings intelligent code review and security analysis directly into your development workflow, helping engineering
              teams identify risks, understand changes and ship with confidence.
            </motion.p>
            <motion.div variants={fadeUp} data-reveal className="mt-9 flex flex-col gap-3 sm:flex-row">
              <a
                href={GET_STARTED_URL}
                className="group inline-flex h-12 items-center justify-center gap-2 rounded-full bg-brand px-6 text-sm font-semibold text-brand-contrast transition-colors duration-150 hover:bg-brand-hover active:scale-[0.98]"
              >
                Get Started
                <ArrowRight aria-hidden="true" className="size-4 transition-transform duration-150 group-hover:translate-x-0.5" />
              </a>
              <a
                href="#how-it-works"
                className="inline-flex h-12 items-center justify-center rounded-full border border-line-strong px-6 text-sm font-semibold text-text-primary transition-colors duration-150 hover:border-brand hover:bg-surface active:scale-[0.98]"
              >
                Explore How It Works
              </a>
            </motion.div>
          </motion.div>
          <ReviewPreview />
        </div>
      </section>
    </MotionConfig>
  );
}
