import Chart from "@/components/charts/Chart.jsx";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useApi } from "@/hooks/useApi";
import { cn } from "@/lib/utils";
import { ErrorState, LoadingState } from "./states.jsx";
import Provenance from "./Provenance.jsx";

const REGIONS = [
  ["ece_natural", "Naturally shipped", "where it was trained"],
  ["ece_blocked", "Blocked population", "where it decides"],
  ["ece_population", "Population-weighted", "the number that hides the failure"],
  ["ece_decision_band", "Decision band", "where the choice actually flips"],
];

export default function CalibrationPanel() {
  const { status, data, error, retry } = useApi("/api/calibration");

  if (status === "loading")
    return (
      <Card>
        <CardHeader>
          <CardTitle>Calibration</CardTitle>
        </CardHeader>
        <CardContent>
          <LoadingState label="calibration" rows={4} />
        </CardContent>
      </Card>
    );
  if (status === "error") return <ErrorState error={error} retry={retry} />;

  const d = data.data;
  const bins = d.deployed.bins;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Well calibrated where it was trained, badly calibrated where it decides</CardTitle>
          <CardDescription>
            AUC {d.auc.toFixed(3)} against an oracle ceiling of {d.oracle_auc_ceiling} — the ceiling
            is low because RTO is genuinely stochastic. Trained on{" "}
            {d.n_train.toLocaleString("en-IN")}, evaluated on {d.n_test.toLocaleString("en-IN")} held
            out.
          </CardDescription>
        </CardHeader>
        <CardContent className="px-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-6">Region</TableHead>
                <TableHead className="text-right">Deployed</TableHead>
                <TableHead className="pr-6 text-right">If recalibrated</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {REGIONS.map(([key, label, note]) => {
                const worse = d.if_recalibrated[key] > d.deployed[key];
                return (
                  <TableRow key={key}>
                    <TableCell className="pl-6">
                      <span className="font-medium">{label}</span>
                      <span className="ml-2 text-xs text-muted-foreground">{note}</span>
                    </TableCell>
                    <TableCell className="tnum text-right font-medium">
                      {d.deployed[key].toFixed(4)}
                    </TableCell>
                    <TableCell
                      className={cn("tnum pr-6 text-right", worse ? "text-fail" : "text-pass")}
                    >
                      {d.if_recalibrated[key].toFixed(4)}
                    </TableCell>
                  </TableRow>
                );
              })}
              <TableRow>
                <TableCell className="pl-6 font-medium">Bias on blocked orders</TableCell>
                <TableCell className="tnum text-right font-medium text-fail">
                  {d.deployed.blocked_bias.toFixed(4)}
                </TableCell>
                <TableCell className="tnum pr-6 text-right text-pass">
                  {d.if_recalibrated.blocked_bias.toFixed(4)}
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>
          <div className="space-y-3 px-6 pt-5 text-sm leading-relaxed text-muted-foreground">
            <p>
              There is deliberately no single headline ECE. The population-weighted figure is{" "}
              <span className="tnum font-medium text-foreground">
                {d.deployed.ece_population.toFixed(4)}
              </span>{" "}
              while the blocked region is{" "}
              <span className="tnum font-medium text-fail">
                {d.deployed.ece_blocked.toFixed(4)}
              </span>{" "}
              — one number would hide the failure completely. That is the incumbent's mistake in a
              statistical costume.
            </p>
            <p>
              So why not recalibrate? Because it makes decisions worse. It halves the blocked-region
              bias and degrades the decision band, where the choice actually flips. Measured over
              five worlds, uncalibrated wins by ₹32,475 ± 11,246 of decision value (ADR-0005).
            </p>
          </div>
          <Provenance envelope={data} className="mx-6 mt-5" />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Reliability, held out</CardTitle>
          <CardDescription>
            Predicted probability against what actually happened, by decile. A perfectly calibrated
            model tracks its own prediction exactly.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <figure className="space-y-1.5">
            <figcaption className="flex items-baseline gap-2 text-sm">
              <span className="size-2 rounded-full bg-[--color-series-1]" aria-hidden="true" />
              <span className="font-medium">Actual outcome rate</span>
            </figcaption>
            <Chart
              values={bins.map((b) => b.actual)}
              labels={bins.map((_, i) => i + 1)}
              color="var(--color-series-1)"
              format={(v) => v.toFixed(2)}
              height={150}
              ariaLabel="Actual RTO rate by predicted-risk decile"
            />
          </figure>
          <figure className="space-y-1.5">
            <figcaption className="flex items-baseline gap-2 text-sm">
              <span className="size-2 rounded-full bg-muted-foreground" aria-hidden="true" />
              <span className="font-medium">What the model predicted</span>
              <span className="text-muted-foreground">the gap between these two is the error</span>
            </figcaption>
            <Chart
              values={bins.map((b) => b.predicted)}
              labels={bins.map((_, i) => i + 1)}
              color="var(--color-muted-foreground)"
              format={(v) => v.toFixed(2)}
              height={150}
              ariaLabel="Predicted RTO probability by decile"
            />
            <p className="pl-[52px] text-xs text-muted-foreground">predicted-risk decile</p>
          </figure>
        </CardContent>
      </Card>
    </div>
  );
}
