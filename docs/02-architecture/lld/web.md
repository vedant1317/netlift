# LLD — `web/`

**Status:** rebuilt 2026-09-05 · **Stack:** React 19 + Vite 6 + Tailwind 4 · **no runtime deps**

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

| Route | Screens |
|---|---|
| `#/` | Hero + animated divergence chart · the finding · four pillars · method · CTA |
| `#/dashboard` | Live queue · the ledger · why the metric fails · calibration · gates |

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

## No charting library, no animation library

Both were removed during the rebuild. Recharts renders nothing until a `ResizeObserver` reports a
non-zero width — the same defect in a different costume — and accounted for most of the bundle.
`LineChart` is a `viewBox` SVG: it needs no measurement, scales to any container, and matches the
hero.

**Bundle: 765 kB → 234 kB** (226 → 73 gzipped).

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
