---
name: "Paper2Defense — Editorial Threat Intelligence"
description: "A crisp, literature-grounded cybersecurity research design system pairing deep slate navy with high-contrast archival paper surfaces and technical monospace precision."
---

## Overview

Paper2Defense is designed for security researchers, threat analysts, and incident responders who translate peer-reviewed academic literature into actionable defensive playbooks. The aesthetic is **editorial technical minimalism**: bright archival paper surfaces, disciplined hairline borders, and high-legibility typography that treats every CVE, arXiv paper ID, and BibTeX citation as a first-class artifact.

## Colors

The palette anchors on deep slate navy (`#002046` / `#1B365D`) to convey institutional rigor and calm authority, paired with crisp off-white paper surfaces (`#FAF9FD` and `#FFFFFF`) and semantic status tokens for live/offline data-source indicators and defensive severity levels.

- **Primary:** Deep slate navy for primary actions, active navigation, and key academic badges.
- **Surface tiers:** Four stepped neutral-cool surfaces (`surface-container-lowest` through `surface-container-high`) create clear spatial hierarchy without heavy shadows.
- **Status roles:** `success` indicates Live Mode (ScholarXIV API connected), `warning` indicates Cached Demo Mode or 403 full-text metadata fallback, and `error` highlights critical threat severity or failed requests.

```yaml
colors:
  success: "#146C2E"
  on-success: "#FFFFFF"
  success-container: "#D3F3D8"
  on-success-container: "#0B461C"
  warning: "#8A5300"
  on-warning: "#FFFFFF"
  warning-container: "#FFE8C7"
  on-warning-container: "#5C3600"
  light:
    primary: "#002046"
    on-primary: "#FFFFFF"
    primary-container: "#1B365D"
    on-primary-container: "#D6E3FF"
    secondary: "#565F70"
    on-secondary: "#FFFFFF"
    secondary-container: "#D7E0F5"
    on-secondary-container: "#131C2B"
    tertiary: "#321C00"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#4F2F00"
    on-tertiary-container: "#FFDDB9"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#FAF9FD"
    on-background: "#1A1B1E"
    surface: "#FAF9FD"
    surface-dim: "#DAD9DD"
    surface-bright: "#FAF9FD"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F4F3F7"
    surface-container: "#EFEDF1"
    surface-container-high: "#E9E7EB"
    surface-container-highest: "#E3E2E6"
    on-surface: "#1A1B1E"
    surface-variant: "#E0E2EC"
    on-surface-variant: "#44474E"
    outline: "#74777F"
    outline-variant: "#C4C6CF"
    inverse-surface: "#2F3033"
    inverse-on-surface: "#F1F0F4"
    inverse-primary: "#AEC7F7"
```

## Typography

**Hubot Sans** anchors page and section headings with geometric clarity. **Commissioner** carries all abstracts, defense playbooks, and UI controls for sustained reading comfort. **Source Code Pro** renders arXiv IDs, BibTeX snippets, MCP tool names, and transparency log timestamps with `tabular-nums` alignment.

```yaml
typography:
  display-md:
    fontFamily: "Hubot Sans"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  display-md-mobile:
    fontFamily: "Hubot Sans"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Hubot Sans"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Hubot Sans"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-sm:
    fontFamily: "Hubot Sans"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Commissioner"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 23px
    letterSpacing: 0px
  body-md:
    fontFamily: "Commissioner"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Commissioner"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Commissioner"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Commissioner"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 15px
    letterSpacing: 0.3px
  mono-sm:
    fontFamily: "Source Code Pro"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop-first 12-column workspace (`max-w-7xl`) with a persistent 260px left navigation & collection rail, a central literature search and defense synthesis canvas, and a collapsible right-hand Transparency & Citation inspector. All spacing adheres to a 4px/8px grid.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is established through **tonal surface steps** and crisp **1px `outline-variant` hairline borders** rather than drop shadows. Primary workspaces sit on `light-surface-container-lowest` (`#FFFFFF`) over a `light-surface` (`#FAF9FD`) canvas. Modals and popovers use subtle ambient elevation only when floating above scrollable panes.

## Shapes

Controlled, technical radii: `4px` for code/citation tags and badges, `8px` for inputs and buttons, and `12px` for paper cards and inspector panels.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  full: 9999px
```

## Motion & Micro-interaction

Transitions are brisk and utilitarian. Interactive controls respond in `120ms` using `ease-out` on color and opacity only. No decorative looping animations.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Precise, objective, security-focused. Avoid marketing fluff.
- **Capitalisation:** Sentence case for headings, buttons, and table headers; uppercase only for standardized acronyms (`CVE`, `SBOM`, `APA`, `MCP`, `API`).
- **Action Labels:** Verb-object phrases (`Search Literature`, `Export BibTeX`, `Save to Collection`, `Inspect Transparency Log`).
- **Transparency:** Always disclose data provenance (`Live ScholarXIV API` vs `Cached Demo Mode`, and `Full Text` vs `Abstract Fallback`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
