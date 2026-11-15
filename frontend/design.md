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
