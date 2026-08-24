/**
 * A small viewBox-driven line chart.
 *
 * Deliberately not a charting library. Recharts measures its parent with a ResizeObserver and
 * renders nothing until that reports a non-zero width -- so it produces an empty box in any
 * environment where layout has not settled or the container is unmeasured, and it accounted for
 * most of the bundle. A viewBox scales to whatever width it is given without measuring anything.
 */
export default function LineChart({
  series,
  xLabels,
  height = 260,
  yFormat = (v) => v,
  xTitle,
  grid = 4,
  className = "",
}) {
  const W = 720;
  const H = height;
  const pad = { l: 8, r: 56, t: 18, b: 34 };
  const iw = W - pad.l - pad.r;
  const ih = H - pad.t - pad.b;

  const all = series.flatMap((s) => s.values);
  const min = Math.min(...all);
  const max = Math.max(...all);
  const span = max - min || 1;

  const xy = (v, i, n) => [
    pad.l + (n === 1 ? iw / 2 : (i / (n - 1)) * iw),
    pad.t + ih - ((v - min) / span) * ih,
  ];

  const toPath = (values) =>
    values
      .map((v, i) => {
        const [x, y] = xy(v, i, values.length);
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  return (
    <div className={className}>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={xTitle || "chart"}>
        {Array.from({ length: grid + 1 }, (_, i) => {
          const y = pad.t + (i / grid) * ih;
          const value = max - (i / grid) * span;
          return (
            <g key={i}>
              <line x1={pad.l} x2={W - pad.r} y1={y} y2={y} stroke="#dfe3e9" strokeWidth="1" />
              <text x={W - pad.r + 8} y={y + 4} fill="#5d6d86" fontSize="11">
                {yFormat(value)}
              </text>
            </g>
          );
        })}

        {series.map((s) => (
          <g key={s.label}>
            {s.fill && (
              <path
                d={`${toPath(s.values)} L${W - pad.r},${pad.t + ih} L${pad.l},${pad.t + ih} Z`}
                fill={s.color}
                opacity="0.08"
              />
            )}
            <path
              d={toPath(s.values)}
              fill="none"
              stroke={s.color}
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeDasharray={s.dashed ? "5 5" : undefined}
            />
            {s.dots !== false &&
              s.values.map((v, i) => {
                const [x, y] = xy(v, i, s.values.length);
                return <circle key={i} cx={x} cy={y} r="3" fill="#fff" stroke={s.color} strokeWidth="2" />;
              })}
          </g>
        ))}

        {xLabels?.map((label, i) => {
          const [x] = xy(min, i, xLabels.length);
          return (
            <text key={i} x={x} y={H - 14} fill="#5d6d86" fontSize="11" textAnchor="middle">
              {label}
            </text>
          );
        })}
        {xTitle && (
          <text x={pad.l + iw / 2} y={H - 1} fill="#5d6d86" fontSize="10" textAnchor="middle">
            {xTitle}
          </text>
        )}
      </svg>

      <div className="mt-3 flex flex-wrap items-center gap-5 text-xs text-rzp-slate">
        {series.map((s) => (
          <span key={s.label} className="flex items-center gap-2">
            <span
              className="h-0.5 w-6 rounded"
              style={{ background: s.color, opacity: s.dashed ? 0.6 : 1 }}
            />
            {s.label}
          </span>
        ))}
      </div>
    </div>
  );
}
