# LLD — `web/`

**Status:** rebuilt 2026-09-05 · **Stack:** React 19 + Vite 6 + Tailwind 4 + shadcn/ui

A landing page and a five-screen dashboard, built to `web/dist` and served by the API so the demo is
one command.

## Visual language

The palette and type are sampled from `razorpay.com`'s computed styles (2026-09-05), because this
plugs into that ecosystem and should look like it belongs there. NetLift is its own product — the
footer says so explicitly, and no Razorpay mark is used.

| | |
|---|---|
| Blue | `#2950DA`, bright `#305EFF` |
| Navy | `#132644`, ink `#192839` |
| Slate | `#40566D`, muted `#5D6D86` |
| Surfaces | `#F0F4F6`, lines `#DFE3E9` |
| Type | **Inter Tight** headings, **Inter** body |
| Headings | weight **500**, tracking **−0.03em** — medium, not bold |
| Buttons | 40px radius, full pills |

Getting the heading weight wrong is the single most obvious way a lookalike reads as *not quite
right*: Razorpay's headings are medium and tight, never heavy.

## Structure

Organised by feature, not by kind — everything about a surface lives in one folder.

```
src/
├── components/ui/       shadcn primitives + Reveal, Counter
├── components/charts/   Chart (viewBox SVG, crosshair + tooltip)
├── features/landing/    Hero, Finding, FeedbackLoop (Divergence), Pillars, Method, Close
├── features/dashboard/  Dashboard shell + one Panel per screen, states, Metric, Provenance
├── hooks/useApi.js      fetch with four states and AbortController
└── lib/utils.js         cn()
```

| Route | Sections |
|---|---|
| `#/` | Hero · the finding · the feedback loop · four pillars · method · close |
| `#/dashboard` | Live queue · the ledger · why the metric fails · calibration · gates |

Landing and dashboard share the same token layer, type scale, shadcn primitives and number
formatting (`rupees()`, en-IN grouping throughout). The landing page was rebuilt on the dashboard's
standard rather than kept as a separate visual language; a site where the marketing page and the
product disagree about how a rupee is written reads as two projects.

Largest component is 116 lines.

## The rule that shapes every component here

> **Animation may only ever enhance. It must never be what makes content visible, or what makes
> navigation happen.**

Learned the hard way, in four layers, on the day of the rebuild
([failures.md](../../03-build/failures.md#2026-09-05--the-ui-rebuild)). In an environment where
frames are throttled — a background tab, a hidden pane, a headless screenshot — every standard
reveal pattern leaves content permanently invisible, with no error.

Concretely:

1. **`Reveal`** sets the final style from JS, with a failsafe timer, and **removes the transition**
   when the failsafe fires. Interpolating from the fallback would reintroduce the bug.
2. **Keyframes animate `transform` only, never `opacity`.** An animation applies its from-state the
   moment it starts; a transform-only keyframe degrades to "element sits where it belongs, visible".
3. **No exit animations on routes or tabs.** `AnimatePresence mode="wait"` once left navigation
   dead: URL changed, route state changed, new page never mounted.
4. **`Counter` writes the true value after a failsafe** whether or not it ever counted. Its failure
   mode was displaying `0` — a wrong number, which is worse than no number in this project of all
   projects.

## Charts are hand-built; components are shadcn

**No charting library.** Recharts renders nothing until a `ResizeObserver` reports a non-zero width
and accounted for most of the original bundle. `Chart` is a `viewBox` SVG with a crosshair and
tooltip — no measurement, renders at any container width including zero.

**shadcn/ui for the component layer** (Card, Badge, Button, Table, Separator), copied in rather than
installed, over Radix primitives. They carry the accessibility semantics; the design tokens are
NetLift's.

**Bundle: 765 kB → 281 kB** (226 → 87 gzipped), including Radix.

## Charts follow the dataviz method

Not taste — a procedure, with the colour part computed rather than eyeballed:

- **One y-scale per plot, always.** The block-rate sweep is **two stacked plots sharing an x-axis**,
  because the reported figure and the true figure differ by ~15×. On a shared scale the truth line
  flattens into a straight edge — which is exactly the misreading this project is about.
- **Series colours are validated, not chosen.** `scripts/validate_palette.js` from the dataviz skill,
  in both modes:

  | Mode | Series | Normal ΔE | CVD ΔE | Result |
  |---|---|---|---|---|
  | light | `#2950DA` / `#EB6834` | 40.0 | 30.1 | PASS |
  | dark | `#5B8DEF` / `#D95926` | 31.0 | 28.1 | PASS |

  The first attempt used the brand amber `#B26A00` as a series colour — a **status** colour used for
  a series, which the method forbids, and it failed the dark-surface lightness band.
- **Status never carries meaning alone.** Pass/fail badges ship an icon *and* a word; red↔green
  separate at only ΔE 6.1 under deuteranopia.
- **The tooltip is never the only way to read a value.** Every chart has a table beside it.
- **Tabular figures on columns, never on the large standalone numbers**, where equal-width digits
  make a figure look mis-kerned.

## The hero

**Nothing but the hero.** A full-bleed photograph, the headline, one paragraph, two buttons. An
earlier version carried an illustration and the twelve-generation chart inside the same `<header>`,
which made the first screen argue three things at once. The chart is a strong enough result to own
a section — it now does, immediately below — and the illustration went entirely: with the photograph
behind it, two competing visuals read as clutter rather than support.

The background is a real warehouse photograph ([Unsplash License](https://unsplash.com/license),
credited in `web/public/img/CREDITS.md`), **processed at build time rather than dimmed with a CSS
overlay**: cropped, desaturated, composited over the brand navy at 34% photo, then given a centred
elliptical well with a blur inside it and a fade at top and bottom.

Baking it in means one decode, no extra stacking context, and a contrast ratio that is measured
rather than hoped for — **16.4:1** behind the copy, with the racking still legible out toward the
corners (mean luminance 31 centre, 53 edges). The well is *centred* because the copy is; an earlier
build had it weighted left for left-aligned text and a scrim on the right for the illustration, and
both had to go with them.

The nav is **absolutely positioned**, not in flow. In flow it consumed 72px at the top, so the
centred copy sat low and left a dead band of empty photograph under the buttons — which reads as a
gap rather than as composition. Out of flow, the copy centres in the full hero.

The height is `min-h-[min(88vh,820px)]`, and the cap is the load-bearing half. The copy block is a
fixed ~380px regardless of viewport, so an uncapped `88vh` spent every additional pixel of window
height on empty photograph at both ends — 272px of dead frame below the buttons at 1050px tall,
which the white 96px of the following section then extended into a 368px continuous run of nothing.
Capped at 820px, and with the first section's top padding cut to 64px, that run is 284px and the
lower band reads as the aisle receding rather than as margin. `min-height` (not `height`) keeps the
box content-driven below the cap, so short and narrow windows grow instead of clipping: verified
unclipped at 1680×1050, 1280×680 and 375×812.

87 kB WebP, JPEG fallback, served via `<picture>`.

## Accessibility floor

Checked, not assumed: every interactive element is a `<button>`/`<a>`, arrow keys move between
sidebar tabs, and text contrast passes WCAG AA throughout — lowest measured pair is 4.94:1 (hero
body on navy); the dashboard's muted text is 5.25:1. Zero horizontal overflow at 375px, where the
sidebar rail collapses to a scrollable tab bar.

## Data fetching

`useApi` renders all four states — loading, error, empty, success — and cancels in-flight requests
with an `AbortController`. Without it, switching tabs quickly can let a slow earlier request resolve
last and paint the previous screen's numbers under the current screen's heading.

## Invariants

1. **Nothing renders at `opacity: 0` once settled.** Verified across both routes and all five
   screens.
2. **Every recorded panel shows its provenance** — seed and the CLI command that reproduces it.
3. **The header states which external APIs are live**, so a viewer is never misled about what is
   real.
4. **The Gates screen exists to show the failures.** Two of five gates failed; burying them would
   undercut everything else.
5. **No headline number is computed in the browser.** The UI renders what the harness produced.

## Running

```bash
npm --prefix web install && npm --prefix web run build
uv run netlift build-artifacts
uv run netlift serve --port 8123
```

## Known rough edges

- No routing library; hash-based, two routes. Deep links to a dashboard *tab* are not supported.
- The live queue fetches once on mount; no polling.
- `LineChart` has no tooltips. Deliberate — the panels state their numbers in prose.
