import { useEffect, useState } from "react";
import { fetchJSON, pct, rupees } from "../api.js";
import { Failed, Loading, Panel } from "./Shell.jsx";

const TONE = {
  block: "text-bad border-bad/40 bg-bad/10",
  ship_cod: "text-good border-good/40 bg-good/10",
  prepaid_offer: "text-warn border-warn/40 bg-warn/10",
};

export default function Queue() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchJSON("/api/queue?limit=40").then(setData).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!data) return <Loading what="the live queue" />;

  return (
    <Panel
      title="Live decision queue"
      subtitle={`Computed live, order by order. Margin ${pct(data.margin_rate, 0)}, exploration ${pct(data.epsilon, 0)}. A risk bucket cannot produce these sentences — that is the product.`}
    >
      <ul className="divide-y divide-edge">
        {data.orders.map((o) => (
          <li key={o.order_id} className="py-3">
            <div className="flex flex-wrap items-baseline gap-3">
              <span className="font-mono text-sm text-muted">
                #{o.order_id}
              </span>
              <span className="font-semibold">{rupees(o.order_value)}</span>
              <span
                className={`rounded border px-2 py-0.5 text-xs font-semibold tracking-wide uppercase ${TONE[o.action]}`}
              >
                {o.action.replace("_", " ")}
              </span>
              {o.explored && (
                <span className="rounded border border-accent/40 bg-accent/10 px-2 py-0.5 text-xs text-accent">
                  exploration · propensity {o.propensity.toFixed(2)}
                </span>
              )}
              <span className="ml-auto text-xs text-muted">
                risk {pct(o.p_rto, 0)} vs break-even {pct(o.breakeven, 0)}
              </span>
            </div>
            <p className="mt-1.5 text-sm text-slate-300">{o.justification}</p>
            {o.address_note && (
              <p className="mt-1 text-xs text-muted">
                {o.address_note}{" "}
                <span className="text-muted/60">
                  — explainability only; these features are not in the model
                  (ADR-0007)
                </span>
              </p>
            )}
          </li>
        ))}
      </ul>
    </Panel>
  );
}
