import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { fetchJSON, pct, rupees } from "../api.js";
import { Failed, Loading, Panel, Provenance } from "./Shell.jsx";

export default function Bias() {
  const [env, setEnv] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/bias").then(setEnv).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!env) return <Loading what="the bias demonstration" />;
  const d = env.data;
  const chart = d.sweep.map((r) => ({
    block: Math.round(r.block_rate * 100),
    truth: Math.round(r.true_net_rupees),
    dashboard: Math.round(r.dashboard_rupees),
  }));

  return (
    <div className="space-y-5">
      <Panel
        title="The dashboard metric has no interior optimum"
        subtitle={`naive_saving sums non-negative costs over the blocked set, so blocking one more order can only increase it. Its maximum is “block everything”. That follows from the metric's definition — it holds for any population, base rate, margin, or risk model.`}
      >
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chart} margin={{ top: 8, right: 16, bottom: 8 }}>
              <CartesianGrid stroke="#262b36" />
              <XAxis
                dataKey="block"
                stroke="#8b93a7"
                fontSize={12}
                label={{
                  value: "block rate (%)",
                  position: "insideBottom",
                  offset: -4,
                  fill: "#8b93a7",
                  fontSize: 12,
                }}
              />
              <YAxis
                stroke="#8b93a7"
                fontSize={12}
                tickFormatter={(v) => `${Math.round(v / 1000)}k`}
              />
              <Tooltip
                contentStyle={{
                  background: "#171a21",
                  border: "1px solid #262b36",
                  fontSize: 12,
                }}
                formatter={(v, n) => [rupees(v), n]}
              />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line
                name="what the dashboard reports"
                dataKey="dashboard"
                stroke="#fbbf24"
                strokeWidth={2}
                dot={false}
              />
              <Line
                name="true net value"
                dataKey="truth"
                stroke="#60a5fa"
                strokeWidth={2}
                dot={{ r: 3 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <p className="mt-4 text-sm">
          At a {pct(d.margin_rate, 0)} margin, where blocking genuinely earns
          money, true value peaks at a{" "}
          <strong>{pct(d.true_optimum_block_rate, 0)}</strong> block rate and
          then falls through zero. A merchant optimising the reported number is
          led past it, destroying{" "}
          <strong className="text-bad">
            {rupees(d.value_destroyed_following_dashboard)}
          </strong>{" "}
          of real value while the reported figure grows{" "}
          <strong className="text-warn">
            {d.dashboard_growth_multiple.toFixed(1)}×
          </strong>
          .
        </p>
        <Provenance envelope={env} />
      </Panel>

      <Panel
        title="Recovering the truth from a decision log"
        subtitle="Estimating the RTO rate among orders the policy would block, using only what production could record."
      >
        <table className="w-full text-sm">
          <thead className="text-xs tracking-wide text-muted uppercase">
            <tr>
              <th className="py-2 text-left">Method</th>
              <th className="py-2 text-right">Estimate</th>
              <th className="py-2 text-right">95% CI</th>
              <th className="py-2 text-right">Covers truth</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-edge">
            <tr>
              <td className="py-2 font-semibold">truth (oracle)</td>
              <td className="py-2 text-right font-semibold">
                {d.truth_rate.toFixed(4)}
              </td>
              <td className="py-2 text-right text-muted">—</td>
              <td className="py-2 text-right text-muted">—</td>
            </tr>
            {Object.entries(d.estimators).map(([name, e]) => {
              const covers = e.ci_low <= d.truth_rate && d.truth_rate <= e.ci_high;
              return (
                <tr key={name}>
                  <td className="py-2">{name}</td>
                  <td className="py-2 text-right">{e.value.toFixed(4)}</td>
                  <td className="py-2 text-right text-muted">
                    [{e.ci_low.toFixed(4)}, {e.ci_high.toFixed(4)}]
                  </td>
                  <td
                    className={`py-2 text-right font-medium ${covers ? "text-good" : "text-bad"}`}
                  >
                    {covers ? "yes" : "NO"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <p className="mt-4 text-sm text-muted">
          The direct method — fit a model on shipped orders, predict on the
          blocked ones — is the obvious approach. Its interval is roughly 30×
          narrower than doubly-robust's and does not contain the truth.
          Confident, and wrong.
        </p>
      </Panel>
    </div>
  );
}
