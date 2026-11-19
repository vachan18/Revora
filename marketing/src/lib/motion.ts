import type { Transition, Variants } from "motion/react";

// Shared timings (seconds) from the ticket's motion system.
export const DURATION = { ui: 0.18, standard: 0.32, section: 0.6 } as const;
export const EASE_OUT: Transition["ease"] = [0.22, 1, 0.36, 1];

export const fadeUp: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: DURATION.section, ease: EASE_OUT } },
};

export const fadeIn: Variants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { duration: DURATION.standard, ease: EASE_OUT } },
};

export const stagger = (step = 0.08, delay = 0): Variants => ({
  hidden: {},
  visible: { transition: { staggerChildren: step, delayChildren: delay } },
});

// Reveal once when ~25% of the element is on screen.
export const inView = { initial: "hidden", whileInView: "visible", viewport: { once: true, amount: 0.25 } } as const;
