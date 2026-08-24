import { useEffect, useState } from "react";
import { fetchJSON, pct, rupees } from "../api.js";
import { Failed, Loading, Panel } from "./ui/Shell.jsx";
import Reveal from "./ui/Reveal.jsx";

const TONE = {
  block: { chip: "bg-bad-soft text-bad", bar: "bg-bad" },
  ship_cod: { chip: "bg-good-soft text-good", bar: "bg-good" },
  prepaid_offer: { chip: "bg-warn-soft text-warn", bar: "bg-warn" },
};

export default function Queue() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/queue?limit=40").then(setData).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!data) return <Panel title="Live decision queue"><Loading what="the queue" /></Panel>;

  return (
    <Panel
      title="Live decision queue"
      subtitle={`Computed live, order by order. Margin ${pct(data.margin_rate, 0)}, exploration ${pct(data.epsilon, 0)}. A risk bucket cannot produce these sentences — that is the product.`}
    >
      <ul className="divide-y divide-rzp-line">
        {data.orders.map((o, i) => {
          const tone = TONE[o.action];
          const ratio = Math.min(o.p_rto / Math.max(o.breakeven, 0.01), 1.6);
          return (
            <Reveal
              key={o.order_id}
              delay={Math.min(i * 0.025, 0.5)}
              className="py-4 first:pt-0"
            >
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-mono text-xs text-rzp-mute">#{o.order_id}</span>
                <span className="display text-lg">{rupees(o.order_value)}</span>
                <span
                  className={`pill px-2.5 py-0.5 text-xs font-medium tracking-wide uppercase ${tone.chip}`}
                >
                  {o.action.replace("_", " ")}
                </span>
                {o.explored && (
                  <span className="pill border border-rzp-blue/30 bg-rzp-blue/5 px-2.5 py-0.5 text-xs text-rzp-blue">
                    exploration · π {o.propensity.toFixed(2)}
                  </span>
                )}
                <span className="ml-auto text-xs text-rzp-mute">
                  risk {pct(o.p_rto, 0)} vs break-even {pct(o.breakeven, 0)}
                </span>
              </div>

              {/* Risk against this order's own break-even. The bar crossing the marker IS the
                  decision -- and the marker sits in a different place for every order. */}
              <div className="relative mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-rzp-wash">
                <div
                  className={`h-full rounded-full ${tone.bar}`}
                  style={{ width: `${(ratio / 1.6) * 100}%` }}
                />
                <div className="absolute top-0 h-full w-px bg-rzp-ink/40" style={{ left: `${(1 / 1.6) * 100}%` }} />
              </div>

              <p className="mt-2.5 text-sm text-rzp-slate">{o.justification}</p>
              {o.address_note && (
                <p className="mt-1 text-xs text-rzp-mute">
                  {o.address_note}
                  <span className="opacity-70"> — explainability only; not in the model (ADR-0007)</span>
                </p>
              )}
            </Reveal>
          );
        })}
      </ul>
    </Panel>
  );
}
