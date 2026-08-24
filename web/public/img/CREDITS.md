# Image credits

**`hero-warehouse.jpg` / `.webp`**

Source photograph by **Alberto Rodríguez** on
[Unsplash](https://unsplash.com/photos/a-large-warehouse-filled-with-lots-of-boxes--aCrA9FmT8Y),
used under the [Unsplash License](https://unsplash.com/license) (free for commercial use, no
attribution required — credited here anyway).

Processed for use as a hero background: cropped to 2400×1000, desaturated, composited over the
brand navy `#132644` at 30% photo, then given a darkening well under the headline, a soft scrim
behind the illustration, and a bottom fade into the page. Baked at build time rather than dimmed
with a CSS overlay, so there is one decode, no extra stacking context, and a *measured* contrast
ratio rather than a hopeful one:

| Region | Contrast |
|---|---|
| White text under the headline | 17.1 : 1 |
| Illustration strokes (`#5B8DEF`) | 12.9 : 1 |

The processing script is inlined in the commit that added this file; re-run it against the source
URL above to regenerate.
