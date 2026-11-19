import type { ReactNode } from "react";
import { MotionConfig, motion } from "motion/react";
import { fadeUp, inView, stagger } from "../../lib/motion";

interface Props {
  id: string;
  index: string;
  eyebrow: string;
  title: ReactNode;
  intro?: ReactNode;
  children: ReactNode;
  centered?: boolean;
}

// Every homepage section is its own island; MotionConfig honours prefers-reduced-motion per island.
export function SectionShell({ id, index, eyebrow, title, intro, children, centered }: Props) {
  return (
    <MotionConfig reducedMotion="user">
      <section id={id} aria-labelledby={`${id}-title`} className="relative px-4 py-20 sm:px-6 md:py-28">
        <div className="mx-auto max-w-6xl">
          <motion.header
            variants={stagger(0.08)}
            {...inView}
            data-reveal
            className={centered ? "mx-auto max-w-2xl text-center" : "max-w-2xl"}
          >
            <motion.p variants={fadeUp} data-reveal className="font-label text-sm font-medium text-brand">
              <span className="font-mono text-text-muted">{index}</span>
              <span aria-hidden="true" className="mx-2 text-line-strong">/</span>
              {eyebrow}
            </motion.p>
            <motion.h2
              id={`${id}-title`}
              variants={fadeUp}
              data-reveal
              className="mt-4 text-3xl font-semibold leading-tight tracking-tight text-text-primary text-balance sm:text-4xl md:text-[2.75rem]"
            >
              {title}
            </motion.h2>
            {intro && (
              <motion.p variants={fadeUp} data-reveal className="mt-5 text-base leading-relaxed text-text-secondary sm:text-lg">
                {intro}
              </motion.p>
            )}
          </motion.header>
          {children}
        </div>
      </section>
    </MotionConfig>
  );
}
