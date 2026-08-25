import { cn } from "@/lib/utils";

/** Percent of the width held clear at each end, so an end cap or a tick label never clips. */
const INSET = 5;
const HEIGHT = 96;
const ZERO_LABEL_Y = 11;
const CI_Y = 34;
const WORLD_Y = 62;
const AXIS_Y = 78;

const finite = (v) => typeof v === "number" && Number.isFinite(v);

/**
 * A point estimate with its confidence interval, against a reference line at zero.
 *
 * A gate is not a scalar measured against a threshold, so it is not drawn as one. The only
 * question a reader has is "could this difference be zero?", and the strongest encoding of that
 * question is the interval itself sitting beside a line at zero: clear of the line, the effect
 * survives; straddling it, the honest answer is that we cannot tell at this sample size.
 *
 * The individual worlds are drawn underneath the interval because n is 5. An interval on its own
 * invites the reader to assume a comfortable sample; five ticks make the sample size impossible to
 * miss, which is the entire point of showing it.
 *
 * They are ticks and not dots because two worlds can land within a pixel of each other -- F3 has a
 * pair 0.9px apart at 375px. A filled dot drawn over its neighbour hides it and the strip silently
 * reports four worlds out of five; a tick with no interior thickens instead, which is the truth.
 *
 * Colour never carries the verdict here -- the series colour is used whether the gate passed or
 * failed, because red/amber/green are status colours in this project and never series colours.
 * The zero line and the words beside the plot carry the verdict instead.
 *
 * There is deliberately no viewBox. x is in percent and y is in CSS pixels, so the dots and
 * strokes are the same physical size at 375px as at 1440px; a scaled viewBox would thin every
 * mark to a hairline on a phone.
 */
export default function IntervalPlot({
  mean,
  ciLow,
  ciHigh,
  points = [],
  format = (v) => `${v}`,
  ariaLabel,
  className,
}) {
  if (![mean, ciLow, ciHigh].every(finite)) return null;
  const worlds = points.filter(finite);

  const low = Math.min(0, ciLow, mean, ...worlds);
  const high = Math.max(0, ciHigh, mean, ...worlds);
  const pad = (high - low || Math.abs(mean) || 1) * 0.12;
  const from = low - pad;
  const to = high + pad;
  const at = (v) => INSET + ((v - from) / (to - from)) * (100 - 2 * INSET);
  const pc = (v) => `${at(v).toFixed(2)}%`;

  return (
    <div className={cn("w-full", className)}>
      <svg width="100%" height={HEIGHT} className="block w-full" role="img" aria-label={ariaLabel}>
        <line
          x1="0"
          x2="100%"
          y1={AXIS_Y}
          y2={AXIS_Y}
          stroke="var(--color-border)"
          strokeWidth="1"
        />
        {/* No difference. Everything on this plot is read against this line. It is labelled at
            the top rather than on the axis, where at 375px it came within 4px of the domain
            label beside it. */}
        <line
          x1={pc(0)}
          x2={pc(0)}
          y1={ZERO_LABEL_Y + 5}
          y2={AXIS_Y}
          stroke="var(--color-muted-foreground)"
          strokeWidth="1"
          strokeDasharray="3 4"
          opacity="0.7"
        />
        <text
          x={pc(0)}
          y={ZERO_LABEL_Y}
          fontSize="11"
          textAnchor="middle"
          fill="var(--color-muted-foreground)"
        >
          0
        </text>

        <line
          x1={pc(ciLow)}
          x2={pc(ciHigh)}
          y1={CI_Y}
          y2={CI_Y}
          stroke="var(--color-series-1)"
          strokeWidth="2"
        />
        {[ciLow, ciHigh].map((v, i) => (
          <line
            key={i}
            x1={pc(v)}
            x2={pc(v)}
            y1={CI_Y - 7}
            y2={CI_Y + 7}
            stroke="var(--color-series-1)"
            strokeWidth="2"
          />
        ))}
        {/* 2px surface ring so the mean separates from the interval it sits on. */}
        <circle
          cx={pc(mean)}
          cy={CI_Y}
          r="5"
          fill="var(--color-series-1)"
          stroke="var(--color-card)"
          strokeWidth="2"
        />

        {worlds.map((v, i) => (
          <line
            key={i}
            x1={pc(v)}
            x2={pc(v)}
            y1={WORLD_Y - 6}
            y2={WORLD_Y + 6}
            stroke="var(--color-series-1)"
            strokeWidth="1.5"
          />
        ))}

        <text x="0" y="92" fontSize="11" textAnchor="start" fill="var(--color-muted-foreground)">
          {format(from)}
        </text>
        <text x="100%" y="92" fontSize="11" textAnchor="end" fill="var(--color-muted-foreground)">
          {format(to)}
        </text>
      </svg>
    </div>
  );
}
