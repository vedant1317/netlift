import { useEffect, useState } from "react";
import { fetchJSON } from "../api.js";
import LineChart from "./ui/LineChart.jsx";
import { Failed, Loading, Panel, Provenance } from "./ui/Shell.jsx";

const REGIONS = [
  ["ece_natural", "Naturally shipped", "where it was trained"],
  ["ece_blocked", "Blocked population", "where it decides"],
  ["ece_population", "Population-weighted", "the number that hides the failure"],
  ["ece_decision_band", "Decision band", "where the choice actually flips"],
];

export default function Calibration() {
  const [env, setEnv] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/calibration").then(setEnv).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!env) return <Loading what="calibration" />;
  const d = env.data;
  const curve = d.deployed.bins.map((b) => ({
    predicted: +b.predicted.toFixed(3),
    actual: +b.actual.toFixed(3),
    perfect: +b.predicted.toFixed(3),
  }));

  return (
    <div className="space-y-5">
      <Panel
        title="Well calibrated where it was trained, badly calibrated where it decides"
        subtitle={`AUC ${d.auc.toFixed(3)} against an oracle ceiling of ${d.oracle_auc_ceiling} — the ceiling is low because RTO is genuinely stochastic. Trained on ${d.n_train.toLocaleString("en-IN")} orders, evaluated on ${d.n_test.toLocaleString("en-IN")} held out.`}
      >
        <table className="w-full text-sm">
          <thead className="text-xs tracking-wide text-rzp-mute uppercase">
            <tr>
              <th className="py-2 text-left">Region</th>
              <th className="py-2 text-right">Deployed</th>
              <th className="py-2 text-right">If recalibrated</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rzp-line">
            {REGIONS.map(([key, label, note]) => {
              const worse = d.if_recalibrated[key] > d.deployed[key];
              return (
                <tr key={key}>
                  <td className="py-2">
                    {label}
                    <span className="ml-2 text-xs text-rzp-mute">{note}</span>
                  </td>
                  <td className="py-2 text-right font-medium">
                    {d.deployed[key].toFixed(4)}
                  </td>
                  <td
                    className={`py-2 text-right ${worse ? "text-bad" : "text-good"}`}
                  >
                    {d.if_recalibrated[key].toFixed(4)}
                  </td>
                </tr>
              );
            })}
            <tr>
              <td className="py-2">Bias on blocked orders</td>
              <td className="py-2 text-right font-medium text-bad">
                {d.deployed.blocked_bias.toFixed(4)}
              </td>
              <td className="py-2 text-right text-good">
                {d.if_recalibrated.blocked_bias.toFixed(4)}
              </td>
            </tr>
          </tbody>
        </table>
        <p className="mt-4 text-sm">
          There is deliberately <strong>no single headline ECE</strong>. The
          population-weighted figure is {d.deployed.ece_population.toFixed(4)}{" "}
          while the blocked region is{" "}
          <strong className="text-bad">
            {d.deployed.ece_blocked.toFixed(4)}
          </strong>{" "}
          — one number would hide the failure completely. That is the
          incumbent's mistake in a statistical costume.
        </p>
        <p className="mt-3 text-sm text-rzp-mute">
          So why not recalibrate? Because it makes decisions worse. It halves
          the blocked-region bias and degrades the decision band, where the
          choice actually flips — the bias lives in the high-risk tail while the
          decision fires near break-even. Measured over five worlds,
          uncalibrated wins by ₹32,475 ± 11,246 of decision value (ADR-0005).
        </p>
        <Provenance envelope={env} />
      </Panel>

      <Panel
        title="Reliability, held out"
        subtitle="Predicted probability against what actually happened, by decile. A perfectly calibrated model sits on the dashed line."
      >
        <LineChart
          height={250}
          xTitle="predicted-risk decile"
          xLabels={curve.map((_, i) => i + 1)}
          yFormat={(v) => v.toFixed(2)}
          series={[
            { label: "actual outcome", color: "#2950da", values: curve.map((b) => b.actual) },
            {
              label: "perfectly calibrated",
              color: "#5d6d86",
              values: curve.map((b) => b.predicted),
              dashed: true,
              dots: false,
            },
          ]}
        />
      </Panel>
    </div>
  );
}
