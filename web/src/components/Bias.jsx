import { useEffect, useState } from "react";
import { fetchJSON, pct, rupees } from "../api.js";
import { Failed, Loading, Panel, Provenance, Table } from "./ui/Shell.jsx";
import LineChart from "./ui/LineChart.jsx";

export default function Bias() {
  const [env, setEnv] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/bias").then(setEnv).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!env) return <Panel title="Why the metric fails"><Loading what="the demonstration" /></Panel>;

  const d = env.data;
  const best = d.sweep.reduce((a, b) => (b.true_net_rupees > a.true_net_rupees ? b : a));

  return (
    <div className="space-y-5">
      <Panel
        title="The dashboard metric has no interior optimum"
        subtitle="naive_saving sums non-negative costs over the blocked set, so blocking one more order can only increase it. Its maximum is “block everything”. That follows from the metric's definition — it holds for any population, base rate, margin, or risk model."
      >
        <LineChart
          height={280}
          xTitle="block rate"
          xLabels={d.sweep.map((r) => pct(r.block_rate, 0))}
          yFormat={(v) => `${Math.round(v / 1000)}k`}
          series={[
            {
              label: "what the dashboard reports",
              color: "#b26a00",
              values: d.sweep.map((r) => r.dashboard_rupees),
              fill: true,
            },
            {
              label: "true net value",
              color: "#2950da",
              values: d.sweep.map((r) => r.true_net_rupees),
            },
          ]}
        />
        <p className="mt-5 text-sm text-rzp-slate">
          At a {pct(d.margin_rate, 0)} margin, where blocking genuinely earns money, true value peaks
          at a <strong className="text-rzp-ink">{pct(best.block_rate, 0)}</strong> block rate and
          then falls through zero. A merchant optimising the reported number is led past it,
          destroying{" "}
          <strong className="text-bad">{rupees(d.value_destroyed_following_dashboard)}</strong> of
          real value while the reported figure grows{" "}
          <strong className="text-warn">{d.dashboard_growth_multiple.toFixed(1)}×</strong>.
        </p>
        <Provenance envelope={env} />
      </Panel>

      <Panel
        title="Recovering the truth from a decision log"
        subtitle="Estimating the RTO rate among orders the policy would block, using only what production could record."
      >
        <Table head={["Method", "Estimate", "95% CI", "Covers truth"]}>
          <tr className="bg-rzp-wash/60">
            <td className="py-3 font-medium">truth (oracle)</td>
            <td className="py-3 text-right font-medium">{d.truth_rate.toFixed(4)}</td>
            <td className="py-3 text-right text-rzp-mute">—</td>
            <td className="py-3 text-right text-rzp-mute">—</td>
          </tr>
          {Object.entries(d.estimators).map(([name, e]) => {
            const covers = e.ci_low <= d.truth_rate && d.truth_rate <= e.ci_high;
            return (
              <tr key={name}>
                <td className="py-3 font-medium">{name}</td>
                <td className="py-3 text-right">{e.value.toFixed(4)}</td>
                <td className="py-3 text-right text-rzp-mute">
                  [{e.ci_low.toFixed(4)}, {e.ci_high.toFixed(4)}]
                </td>
                <td className="py-3 text-right">
                  <span
                    className={`pill px-2.5 py-0.5 text-xs font-medium ${covers ? "bg-good-soft text-good" : "bg-bad text-white"}`}
                  >
                    {covers ? "yes" : "NO"}
                  </span>
                </td>
              </tr>
            );
          })}
        </Table>
        <p className="mt-5 text-sm text-rzp-slate">
          The direct method — fit a model on shipped orders, predict on the blocked ones — is what
          most engineers reach for first. Its interval is roughly 30× narrower than doubly-robust's
          and does not contain the truth. Confident, and wrong.
        </p>
      </Panel>
    </div>
  );
}
