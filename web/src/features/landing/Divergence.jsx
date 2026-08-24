import { useEffect, useRef, useState } from "react";

/** The 12 generations from `netlift feedback-loop`, at seed 20260905. */
const REPORTED = [681568, 683094, 912692, 1128217, 1355913, 1587587, 1831804, 2031944, 2261535, 2492261, 2713443, 2948519];
const TRUTH = [-95029, -123704, -131188, -185760, -183572, -208240, -244050, -299850, -329539, -364777, -408206, -408369];
const BLOCK = [18, 18, 24, 30, 36, 42, 48, 54, 60, 66, 72, 78];

const W = 720;
const H = 300;
const PAD = { l: 56, r: 56, t: 24, b: 36 };

function path(series, min, max) {
  const iw = W - PAD.l - PAD.r;
  const ih = H - PAD.t - PAD.b;
  return series
    .map((v, i) => {
      const x = PAD.l + (i / (series.length - 1)) * iw;
      const y = PAD.t + ih - ((v - min) / (max - min)) * ih;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

/**
 * Two lines from the same twelve retraining generations. One is what the merchant is shown;
 * the other is what actually happened. They point in opposite directions, which is the entire
 * argument -- so the chart draws them simultaneously rather than one after the other.
 */
export default function Divergence() {
  const ref = useRef(null);
  const [drawn, setDrawn] = useState(false);
  const [immediate, setImmediate] = useState(false);

  // CSS stroke-dash draw rather than a JS path animation. A JS draw holds pathLength at 0 until
  // frames arrive; if they never do, the chart is an empty box. Here the dash offset animates to
  // 0 and the final computed style is a fully drawn line either way.
  useEffect(() => {
    const node = ref.current;
    const show = () => setDrawn(true);
    if (typeof IntersectionObserver === "undefined" || !node) {
      show();
      return;
    }
    const observer = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { show(); observer.disconnect(); }
    }, { threshold: 0.3 });
    observer.observe(node);
    const failsafe = setTimeout(() => { setImmediate(true); show(); }, 900);
    return () => { observer.disconnect(); clearTimeout(failsafe); };
  }, []);

  const rMin = Math.min(...REPORTED) * 0.85;
  const rMax = Math.max(...REPORTED) * 1.05;
  const tMin = Math.min(...TRUTH) * 1.1;
  const tMax = Math.max(...TRUTH) * 0.4;

  // A transition interpolates, and interpolation needs frames. If we had to fall back, skip it --
  // otherwise the line stays at dashoffset 1200, i.e. invisible, in exactly the situation the
  // fallback exists for.
  const drawStyle = (delay = 0) => ({
    strokeDasharray: 1200,
    strokeDashoffset: drawn ? 0 : 1200,
    transition: immediate ? "none" : `stroke-dashoffset 2.2s cubic-bezier(.16,1,.3,1) ${delay}s`,
  });

  return (
    <div ref={ref} className="w-full">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img"
aria-label="Reported savings rising while true value falls, across twelve retraining generations">
        <defs>
          <linearGradient id="reportedFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#d95926" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#d95926" stopOpacity="0" />
          </linearGradient>
        </defs>

        {[0, 0.25, 0.5, 0.75, 1].map((f) => (
          <line key={f} x1={PAD.l} x2={W - PAD.r}
            y1={PAD.t + f * (H - PAD.t - PAD.b)} y2={PAD.t + f * (H - PAD.t - PAD.b)}
            stroke="rgba(255,255,255,.08)" strokeWidth="1" />
        ))}

        <path d={`${path(REPORTED, rMin, rMax)} L${W - PAD.r},${H - PAD.b} L${PAD.l},${H - PAD.b} Z`}
          fill="url(#reportedFill)"
          style={{ opacity: drawn ? 1 : 0, transition: immediate ? "none" : "opacity .8s ease 1.4s" }} />

        <path d={path(REPORTED, rMin, rMax)} fill="none" stroke="#d95926" strokeWidth="2.5"
          strokeLinecap="round" style={drawStyle()} />
        <path d={path(TRUTH, tMin, tMax)} fill="none" stroke="#5b8def" strokeWidth="2.5"
          strokeLinecap="round" style={drawStyle()} />

        <g style={{ opacity: drawn ? 1 : 0, transition: immediate ? "none" : "opacity .5s ease 2.1s" }}>
          <text x={W - PAD.r + 6} y={PAD.t + 14} fill="#d95926" fontSize="12" fontWeight="500">4.3×</text>
          <text x={W - PAD.r + 6} y={H - PAD.b - 4} fill="#5b8def" fontSize="12" fontWeight="500">−₹408k</text>
        </g>

        {BLOCK.map((b, i) => (
          <text key={i} x={PAD.l + (i / (BLOCK.length - 1)) * (W - PAD.l - PAD.r)} y={H - 12}
            fill="rgba(255,255,255,.35)" fontSize="10" textAnchor="middle">{b}%</text>
        ))}
        <text x={W / 2} y={H - 0} fill="rgba(255,255,255,.3)" fontSize="10" textAnchor="middle">
          block rate, generation 1 → 12
        </text>
      </svg>

      <div className="mt-4 flex flex-wrap items-center justify-center gap-6 text-xs">
        <span className="flex items-center gap-2 text-white/60">
          <span className="h-0.5 w-6 rounded bg-[#d95926]" /> what the dashboard reports
        </span>
        <span className="flex items-center gap-2 text-white/60">
          <span className="h-0.5 w-6 rounded bg-[#5b8def]" /> what actually happened
        </span>
      </div>
    </div>
  );
}
