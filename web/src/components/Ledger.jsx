import { useEffect, useState } from "react";
import { fetchJSON, pct, rupees } from "../api.js";
import { Failed, Loading, Panel, Provenance, Stat, Table } from "./ui/Shell.jsx";
import Counter from "./ui/Counter.jsx";

export default function Ledger() {
  const [env, setEnv] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/ledger").then(setEnv).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!env) return <Panel title="The ledger"><Loading what="the ledger" /></Panel>;
  const d = env.data;

  return (
    <div className="space-y-5">
      <Panel
        title="The four-number ledger"
        subtitle={`${d.n_orders.toLocaleString("en-IN")} orders, ${d.n_blocked.toLocaleString("en-IN")} blocked. The second number is the one Track 02 asks for by name — and the one the incumbent architecture cannot produce at all.`}
      >
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          <Stat
            label="Returns genuinely averted"
            value={<Counter to={d.estimated.returns_averted} />}
            sub={`truth ${Math.round(d.oracle.returns_averted).toLocaleString("en-IN")}`}
          />
          <Stat
            label="Genuine orders suppressed"
            tone="bad"
            value={<Counter to={d.estimated.orders_suppressed} />}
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
        <p className="mt-6 text-sm text-rzp-slate">
          Recovered by doubly-robust estimation from a decision log alone — no counterfactuals,
          because nobody has those. Effective sample size {Math.round(d.estimated.effective_n)} from
          the logged exploration arm.
        </p>
        <Provenance envelope={env} />
      </Panel>

      <Panel
        title="What the dashboard would report instead"
        subtitle="Derived from blocked orders. A blocked order never ships, so none of its outcome is observable."
      >
        <Table head={["Metric", "Rupees", "What it assumes"]}>
          {d.dashboard_metric.map((m) => (
            <tr key={m.variant}>
              <td className="py-3 pr-4 font-medium">{m.variant}</td>
              <td className="py-3 pr-6 text-right font-medium text-warn">{rupees(m.rupees)}</td>
              <td className="py-3 text-right text-xs text-rzp-mute">{m.description}</td>
            </tr>
          ))}
          <tr className="bg-rzp-wash/60">
            <td className="py-3 pr-4 font-medium">truth (oracle)</td>
            <td
              className={`py-3 pr-6 text-right font-medium ${d.oracle.net_rupees >= 0 ? "text-good" : "text-bad"}`}
            >
              {rupees(d.oracle.net_rupees)}
            </td>
            <td className="py-3 text-right text-xs text-rzp-mute">
              counterfactuals, visible only in simulation
            </td>
          </tr>
        </Table>
      </Panel>
    </div>
  );
}
