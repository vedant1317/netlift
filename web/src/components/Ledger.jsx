import { useEffect, useState } from "react";
import { fetchJSON, pct, rupees } from "../api.js";
import { Failed, Loading, Panel, Provenance, Stat } from "./Shell.jsx";

export default function Ledger() {
  const [env, setEnv] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/ledger").then(setEnv).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!env) return <Loading what="the ledger" />;
  const d = env.data;

  return (
    <div className="space-y-5">
      <Panel
        title="The four-number ledger"
        subtitle={`${d.n_orders.toLocaleString("en-IN")} orders, ${d.n_blocked.toLocaleString("en-IN")} blocked. The second number is the one Track 02 asks for by name, and the one the incumbent architecture cannot produce at all.`}
      >
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          <Stat
            label="Returns genuinely averted"
            value={Math.round(d.estimated.returns_averted).toLocaleString(
              "en-IN",
            )}
            sub={`truth ${d.oracle.returns_averted.toLocaleString("en-IN")}`}
          />
          <Stat
            label="Genuine orders suppressed"
            tone="bad"
            value={Math.round(d.estimated.orders_suppressed).toLocaleString(
              "en-IN",
            )}
            sub={`truth ${d.oracle.orders_suppressed.toLocaleString("en-IN")}`}
          />
          <Stat
            label="False-positive rate"
            tone="bad"
            value={pct(d.estimated.false_positive_rate)}
            sub={`[${pct(d.estimated.fpr_ci[0])}, ${pct(d.estimated.fpr_ci[1])}] · truth ${pct(d.oracle.false_positive_rate)}`}
          />
          <Stat
            label="Net vs shipping everything"
            tone={d.estimated.net_rupees >= 0 ? "good" : "bad"}
            value={rupees(d.estimated.net_rupees)}
            sub={`[${rupees(d.estimated.net_ci[0])}, ${rupees(d.estimated.net_ci[1])}]`}
          />
        </div>
        <p className="mt-5 text-sm text-muted">
          Recovered by doubly-robust estimation from a decision log alone — no
          counterfactuals, because nobody has those. Effective sample size{" "}
          {Math.round(d.estimated.effective_n)} from the logged exploration arm.
        </p>
        <Provenance envelope={env} />
      </Panel>

      <Panel
        title="What the dashboard would report instead"
        subtitle="Razorpay's RTO Insights reports “Cost Saved by COD Intelligence”, derived from blocked orders. A blocked order never ships, so none of its outcome is observable."
      >
        <table className="w-full text-sm">
          <tbody className="divide-y divide-edge">
            {d.dashboard_metric.map((m) => (
              <tr key={m.variant}>
                <td className="py-2 pr-4 font-medium">{m.variant}</td>
                <td className="py-2 pr-4 text-right font-semibold text-warn">
                  {rupees(m.rupees)}
                </td>
                <td className="py-2 text-muted">{m.description}</td>
              </tr>
            ))}
            <tr>
              <td className="py-2 pr-4 font-medium">truth (oracle)</td>
              <td
                className={`py-2 pr-4 text-right font-semibold ${d.oracle.net_rupees >= 0 ? "text-good" : "text-bad"}`}
              >
                {rupees(d.oracle.net_rupees)}
              </td>
              <td className="py-2 text-muted">
                counterfactuals, visible only in simulation
              </td>
            </tr>
          </tbody>
        </table>
      </Panel>
    </div>
  );
}
