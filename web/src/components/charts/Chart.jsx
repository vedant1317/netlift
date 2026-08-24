import { useId, useState } from "react";
import { cn } from "@/lib/utils";

const PAD = { l: 52, r: 16, t: 14, b: 30 };

/**
 * A single-measure line plot with a crosshair and tooltip.
 *
 * One y-scale, always. Two measures whose ranges differ by an order of magnitude get two of these
 * stacked, sharing an x-axis -- never two scales on one plot, which is the most common way a chart
 * misleads. The values are also available in the table beside each chart, so the tooltip is never
 * the only way to read a number.
 */
export default function Chart({
  values,
  labels,
  color = "var(--color-series-1)",
  height = 180,
  format = (v) => v,
  formatLabel = (l) => l,
  zeroLine = false,
  className,
  ariaLabel,
}) {
  const id = useId();
  const [hover, setHover] = useState(null);
  const W = 640;
  const H = height;
  const iw = W - PAD.l - PAD.r;
  const ih = H - PAD.t - PAD.b;

  const min = Math.min(...values, zeroLine ? 0 : Infinity);
  const max = Math.max(...values, zeroLine ? 0 : -Infinity);
  const span = max - min || 1;

  const x = (i) => PAD.l + (values.length === 1 ? iw / 2 : (i / (values.length - 1)) * iw);
  const y = (v) => PAD.t + ih - ((v - min) / span) * ih;

  const line = values.map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const ticks = [max, min + span / 2, min];

  return (
    <div className={cn("relative", className)}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full touch-none"
        role="img"
        aria-label={ariaLabel}
        onPointerLeave={() => setHover(null)}
        onPointerMove={(event) => {
          const rect = event.currentTarget.getBoundingClientRect();
          const px = ((event.clientX - rect.left) / rect.width) * W;
          const i = Math.round(((px - PAD.l) / iw) * (values.length - 1));
          setHover(i >= 0 && i < values.length ? i : null);
        }}
      >
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} stroke="var(--color-border)" strokeWidth="1" />
            <text x={PAD.l - 8} y={y(t) + 3.5} textAnchor="end" fontSize="10.5" fill="var(--color-muted-foreground)">
              {format(t)}
            </text>
          </g>
        ))}

        {zeroLine && min < 0 && max > 0 && (
          <line x1={PAD.l} x2={W - PAD.r} y1={y(0)} y2={y(0)} stroke="var(--color-muted-foreground)" strokeWidth="1" opacity="0.45" />
        )}

        <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />

        {hover !== null && (
          <g pointerEvents="none">
            <line x1={x(hover)} x2={x(hover)} y1={PAD.t} y2={PAD.t + ih} stroke="var(--color-muted-foreground)" strokeWidth="1" opacity="0.5" />
            {/* 2px surface ring so the marker separates from the line it sits on */}
            <circle cx={x(hover)} cy={y(values[hover])} r="5" fill={color} stroke="var(--color-card)" strokeWidth="2" />
          </g>
        )}

        {labels?.map((label, i) => (
          <text key={i} x={x(i)} y={H - 10} fontSize="10.5" textAnchor="middle" fill="var(--color-muted-foreground)">
            {formatLabel(label, i)}
          </text>
        ))}
      </svg>

      {hover !== null && (
        <div
          className="pointer-events-none absolute -top-1 rounded-md border border-border bg-popover px-2.5 py-1.5 text-xs shadow-sm"
          style={{ left: `${(x(hover) / W) * 100}%`, transform: "translateX(-50%)" }}
          role="status"
        >
          <span className="text-muted-foreground">{formatLabel(labels?.[hover], hover)}</span>
          <span className="ml-2 font-medium tnum">{format(values[hover])}</span>
        </div>
      )}
      <span className="sr-only" id={id}>
        {ariaLabel}
      </span>
    </div>
  );
}
