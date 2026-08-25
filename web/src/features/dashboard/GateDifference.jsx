import IntervalPlot from "@/components/charts/IntervalPlot.jsx";
import { compactRupees, rupees } from "@/hooks/useApi";

const finite = (v) => typeof v === "number" && Number.isFinite(v);

const signed = (v, digits) =>
  `${v < 0 ? "−" : "+"}${Math.abs(v).toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;

/**
 * Units are declared by whatever produced the comparison, never inferred from the magnitude.
 * These gates are measured in two different things -- rupees of decision value and RTOs prevented
 * per Rs 100 -- and a component that guessed would eventually put a rupee sign on a rate.
 */
const UNITS = {
  rupees: { full: (v) => rupees(v, { sign: true }), axis: compactRupees, noun: "rupees of decision value" },
  rtos_per_100: { full: (v) => signed(v, 3), axis: (v) => signed(v, 1), noun: "RTOs prevented per ₹100" },
};

/** What we render when the producer did not say. We do not invent a currency. */
const UNSTATED = { full: (v) => signed(v, 2), axis: (v) => signed(v, 1), noun: null };

const formatP = (p) => (p < 0.0001 ? "< 0.0001" : p.toFixed(4).replace(/0+$/, "").replace(/\.$/, ""));

/** A comparison is usable only if it has the three numbers the plot is made of. */
export function comparisonsOf(gate) {
  const raw = gate?.difference;
  const list = Array.isArray(raw) ? raw : raw ? [raw] : [];
  return list.filter((d) => d && finite(d.mean) && finite(d.ci_low) && finite(d.ci_high));
}

/** One paired comparison: the interval, the five worlds behind it, and the figures in words. */
export default function GateDifference({ difference, unit }) {
  const u = UNITS[difference.unit ?? unit] ?? UNSTATED;
  const worlds = (difference.differences ?? []).filter(finite);
  const alpha = finite(difference.alpha) ? difference.alpha : 0.05;
  const level = `${Math.round((1 - alpha) * 100)}%`;
  const clearsZero = difference.ci_low > 0 || difference.ci_high < 0;
  const n = finite(difference.n) ? difference.n : worlds.length || null;

  const figures = [
    ["mean", u.full(difference.mean)],
    [`${level} CI`, `${u.full(difference.ci_low)} to ${u.full(difference.ci_high)}`],
    finite(difference.t) &&
      finite(difference.df) && [`t(${difference.df})`, difference.t.toFixed(2).replace("-", "−")],
    finite(difference.p_value) && ["p", formatP(difference.p_value)],
    n && ["worlds", `${n}`],
  ].filter(Boolean);

  return (
    <figure className="mt-4 space-y-2">
      <figcaption className="text-xs text-muted-foreground">
        {difference.label ? `${difference.label} — ` : "Per-world difference — "}
        {u.noun ?? "unit not reported by the harness"}
      </figcaption>

      <IntervalPlot
        mean={difference.mean}
        ciLow={difference.ci_low}
        ciHigh={difference.ci_high}
        points={worlds}
        format={u.axis}
        ariaLabel={
          `Mean difference ${u.full(difference.mean)}, ${level} confidence interval ` +
          `${u.full(difference.ci_low)} to ${u.full(difference.ci_high)}, against a reference ` +
          `line at zero which the interval ${clearsZero ? "does not cross" : "crosses"}` +
          (worlds.length ? `. ${worlds.length} per-world differences: ${worlds.map(u.full).join(", ")}.` : ".")
        }
      />

      <dl className="tnum flex flex-wrap gap-x-5 gap-y-1 text-xs">
        {figures.map(([label, value]) => (
          <div key={label} className="flex min-w-0 gap-1.5">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="font-medium">{value}</dd>
          </div>
        ))}
      </dl>

      <p className="text-xs leading-relaxed text-muted-foreground">
        {clearsZero
          ? `The interval lies entirely ${difference.ci_low > 0 ? "above" : "below"} zero, so the difference holds at the ${Math.round(alpha * 100)}% level.`
          : `The interval spans zero${n ? `, across ${n} worlds` : ""} — the comparison cannot separate this difference from none, which is not the same as showing there is none.`}
        {worlds.length === 0 && " Per-world values were not recorded, so the sample is not shown."}
      </p>
    </figure>
  );
}
