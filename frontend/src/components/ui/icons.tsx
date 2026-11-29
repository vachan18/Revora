import React from 'react'

export const GithubIcon: React.FC<React.SVGProps<SVGSVGElement>> = (props) => (
  <svg
    viewBox="0 0 24 24"
    width="16"
    height="16"
    stroke="currentColor"
    strokeWidth="2"
    fill="none"
    strokeLinecap="round"
    strokeLinejoin="round"
    {...props}
  >
    <path d="M15 22v-4a4.8 4.8 0 0 0-1-3.5c3 0 6-2 6-5.5.08-1.25-.27-2.48-1-3.5.28-1.15.28-2.35 0-3.5 0 0-1 0-3 1.5-2.64-.5-5.36-.5-8 0C6 2 5 2 5 2c-.3 1.15-.3 2.35 0 3.5A5.403 5.403 0 0 0 4 9c0 3.5 3 5.5 6 5.5-.39.49-.68 1.05-.85 1.65-.17.6-.22 1.23-.15 1.85v4" />
    <path d="M9 18c-4.51 2-5-2-7-2" />
  </svg>
)

export const GithubFilledIcon: React.FC<React.SVGProps<SVGSVGElement>> = (props) => (
  <svg
    viewBox="0 0 24 24"
    width="20"
    height="20"
    fill="currentColor"
    aria-hidden="true"
    {...props}
  >
    <path
      fillRule="evenodd"
      clipRule="evenodd"
      d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
    />
  </svg>
)

/**
 * REVORA brand mark: the full app tile (dark rounded square, layered "R"
 * swooshes, baseline and mint node). Kept in sync with public/favicon.svg and
 * marketing/public/favicon.svg. Decorative by default; pass `aria-hidden={false}`
 * plus a `<title>`/`aria-label` where it must be announced.
 */
export const RevoraLogoMark: React.FC<React.SVGProps<SVGSVGElement>> = ({ className, ...props }) => (
  <svg
    viewBox="0 0 512 512"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
    aria-hidden="true"
    focusable="false"
    {...props}
  >
    <rect width="512" height="512" rx="112" fill="#2B2049" />
    <path
      fill="#B9A7F7"
      d="M107 58C130 93 170 92 250 91C370 88 400 180 345 268C370 190 330 140 250 140C170 140 125 135 107 58Z"
    />
    <path
      fill="#9D86EC"
      d="M110 130C140 163 180 166 250 168C330 170 365 230 340 300C346 322 368 346 394 378H360C340 345 318 300 305 255C285 215 240 215 190 212C140 210 115 180 110 130Z"
    />
    <path fill="#7A48DE" d="M128 238C190 215 300 250 335 378H305C270 300 190 282 128 323Z" />
    <path stroke="#9D86EC" strokeWidth="12" strokeLinecap="round" d="M60 378H452" />
    <circle cx="342" cy="378" r="31" fill="#2B2049" />
    <circle cx="342" cy="378" r="19" fill="#7DEBC6" />
  </svg>
)
