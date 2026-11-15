---
version: alpha
name: Linear Dark
description: A stark, product-led dark system with crisp typography, subtle depth, and a restrained accent.
colors:
  primary: "#7170ff"
  secondary: "#f7f8f8"
  tertiary: "#9aa0a6"
  neutral: "#08090a"
  surface: "#0f1011"
  on-surface: "#f7f8f8"
  error: "#ff5a5f"
  border-subtle: "#ffffff14"
  border-strong: "#e5e5e6"
  text-muted: "#8b9098"
typography:
  headline-display:
    fontFamily: "Inter Variable"
    fontSize: "72px"
    fontWeight: 510
    lineHeight: "86px"
    letterSpacing: "-1.408px"
  headline-lg:
    fontFamily: "Inter Variable"
    fontSize: "49px"
    fontWeight: 510
    lineHeight: "72px"
    letterSpacing: "-1.584px"
  headline-md:
    fontFamily: "Inter Variable"
    fontSize: "33px"
    fontWeight: 510
    lineHeight: "40px"
    letterSpacing: "-0.24px"
  headline-sm:
    fontFamily: "Inter Variable"
    fontSize: "22px"
    fontWeight: 510
    lineHeight: "28px"
    letterSpacing: "0px"
  body-lg:
    fontFamily: "Inter Variable"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: "24px"
    letterSpacing: "-0.165px"
  body-md:
    fontFamily: "Inter Variable"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: "24px"
    letterSpacing: "-0.165px"
  body-sm:
    fontFamily: "Inter Variable"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: "20px"
    letterSpacing: "-0.08px"
  label-lg:
    fontFamily: "Inter Variable"
    fontSize: "16px"
    fontWeight: 510
    lineHeight: "24px"
    letterSpacing: "-0.02px"
  label-md:
    fontFamily: "Inter Variable"
    fontSize: "14px"
    fontWeight: 510
    lineHeight: "20px"
    letterSpacing: "-0.01px"
  label-sm:
    fontFamily: "Inter Variable"
    fontSize: "12px"
    fontWeight: 510
    lineHeight: "16px"
    letterSpacing: "0px"
  code-sm:
    fontFamily: "Berkeley Mono"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: "16px"
    letterSpacing: "0px"
rounded:
  none: "0px"
  sm: "4px"
  md: "8px"
  lg: "9px"
  xl: "12px"
  full: "9999px"
spacing:
  xs: "8px"
  sm: "20px"
  md: "36px"
  lg: "48px"
  xl: "78px"
components:
  button-primary:
    backgroundColor: "{colors.border-strong}"
    textColor: "{colors.neutral}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    padding: "14px 20px"
    height: "44px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.on-surface}"
    typography: "{typography.label-lg}"
    rounded: "{rounded.full}"
    padding: "14px 20px"
    height: "44px"
  button-tertiary:
    backgroundColor: "transparent"
    textColor: "{colors.on-surface}"
    typography: "{typography.body-lg}"
    rounded: "{rounded.none}"
    padding: "0px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    rounded: "{rounded.lg}"
    padding: "12px 16px 16px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    rounded: "{rounded.full}"
    padding: "12px 16px"
  chip:
    backgroundColor: "#1a1b1d"
    textColor: "{colors.on-surface}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.full}"
    padding: "6px 10px"
---

# Linear Dark Design System

## Overview
Linear’s visual language is austere, fast, and highly product-centric, aimed at teams that value clarity over decoration. The tone is professional and quietly premium, with a dark canvas that lets text, icons, and one vivid accent do most of the work. Layouts feel spacious at the page level but dense inside the app shell, balancing editorial hero moments with information-rich product views.

## Colors
- **Primary (#7170FF):** A cool violet-blue accent used sparingly for product highlights, selected states, and subtle calls to action. It provides energy without breaking the restrained dark aesthetic.
- **Secondary (#F7F8F8):** The main light text and icon color. It reads as near-white rather than stark white, preserving softness against the dark background.
- **Tertiary (#9AA0A6):** A muted slate used for secondary text, metadata, and low-emphasis UI. It supports hierarchy without introducing visual noise.
- **Neutral (#08090A):** The near-black page background that establishes the brand’s dramatic contrast and makes the UI feel immersive.
- **Surface (#0F1011):** Slightly lifted from the background, used for panels, cards, and app chrome. It creates depth through tonal separation rather than bright layering.
- **On-surface (#F7F8F8):** The default text color for content placed on dark surfaces.
- **Error (#FF5A5F):** Reserved for destructive or alert states; it should remain rare and highly legible.
- **Border-subtle (#FFFFFF14):** A translucent edge tone used for containers and separators, keeping boundaries visible but understated.
- **Border-strong (#E5E5E6):** A light neutral used for the prominent pill button and the strongest interactive emphasis.
- **Text-muted (#8B9098):** Supporting copy and low-priority labels; keep it below primary text in visual weight.

## Typography
Inter Variable is the primary voice across the interface, with a modern, compact, and highly legible feel. Headlines use a slight negative letter-spacing and a medium weight around 510, which gives the large marketing copy a precise, engineered tone rather than a friendly one. Body text stays neutral at 400 weight with generous line height, while labels and controls rise to the same medium weight for crisp hierarchy.

Headline sizes scale from 72px down to 22px, allowing the system to support both hero marketing and dense app content. Body text centers around 15–16px with 24px line height for readable paragraphs and interface descriptions. Berkeley Mono is used for code-like tokens and inline technical snippets, reinforcing the product/engineering audience. Uppercase styling is not dominant; the visual system relies more on weight, spacing, and contrast than on caps lock treatments.

## Layout & Spacing
The page uses a wide, centered composition with a strong hero area above a framed product screenshot. Spacing is based on a clear modular rhythm: 8px for tight micro-gaps, then 20px, 36px, 48px, and 78px for progressively larger separations between sections. This creates a feel that is spacious at the page level while remaining tightly organized in navigation and product UI.

Containers and cards favor crisp alignment and controlled widths rather than fully fluid, airy layouts. Section padding should be generous, especially on dark backgrounds where whitespace becomes part of the visual structure. Within app panels, use compact internal padding and consistent gutter spacing so information density stays high without feeling crowded.

## Elevation & Depth
Depth is subtle and mostly tonal. Instead of dramatic shadows, the system uses near-black surface shifts, thin translucent borders, and occasional inset highlights to define layers. The result is a flat-but-precise look that feels modern and technical rather than glossy.

Use borders and slight background contrast to separate cards, drawers, and controls. The strongest visual lift comes from the bright button treatment and from the contrast between the background, the surface panels, and the text. Shadows should remain minimal and functional; avoid heavy blur or soft floating effects.

## Shapes
The shape language is rounded but disciplined. Buttons are fully pill-shaped, while cards use a modest 9px radius that softens the dark rectangles without making them feel playful. Inputs and chips should follow the same rounded logic, especially for interactive elements, to keep the system consistent.

Overall, the geometry feels engineered and polished rather than organic. Corners are smooth, but not overly soft; the design prefers precision and restraint over expressive curvature.

## Components
Buttons are a core brand signal. Use `button-primary` for the strongest action: light neutral fill, dark text, pill radius, 14px by 20px padding, and a 44px minimum height. Use `button-secondary` for dark-surface actions; it should feel quieter, with transparent fill and subtle edge treatment. Use `button-tertiary` for plain text links or inline actions where structure should disappear. Hover and focus states should preserve the minimal aesthetic: prefer slight contrast shifts, border reinforcement, or subtle brightness changes over large motion or glow.

Cards should use the `card` treatment: surface background, thin border, 9px radius, and compact internal padding. Cards are meant to hold dense product information, so keep visual noise low and type hierarchy clear. If a card contains nested controls, preserve the same border-subtle language rather than introducing new container styles.

Inputs should feel like compact pills or inset fields depending on context, with understated borders and dark surfaces. Keep text bright, placeholder copy muted, and focus states clear but restrained. Avoid oversized field heights; the interface prefers efficiency and compactness.

Chips use small pill shapes with high legibility and modest padding. They are ideal for labels, status tags, and lightweight metadata. Tooltips and popovers should follow the same dark-surface, thin-border approach so they feel native to the system.

Lists and navigation items should use icon-first alignment, muted secondary labels, and selected-state emphasis through background lift or brighter text rather than heavy color fills. Inline code snippets should use the mono face and a slightly raised dark chip treatment. Checkbox and radio controls, if used, should be tiny, precise, and high-contrast, never oversized or decorative.

## Do's and Don'ts
- Do keep most surfaces nearly black and differentiate layers with subtle tonal shifts.
- Do use Inter Variable for nearly all UI text, reserving Berkeley Mono only for code-like content.
- Do make primary actions pill-shaped and compact, with strong contrast and minimal ornament.
- Do preserve the restrained accent; use primary color sparingly for emphasis and state.
- Don't introduce bright gradients, glossy highlights, or heavy shadows.
- Don't use overly soft or playful corner radii; the system should remain precise and product-led.
- Don't overuse uppercase, decorative tracking, or overly stylized typography treatments.
- Don't crowd cards and panels with unnecessary borders, fills, or competing accent colors.
