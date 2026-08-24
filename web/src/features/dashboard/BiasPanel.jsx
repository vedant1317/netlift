import Chart from "@/components/charts/Chart.jsx";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { compactRupees, pct, rupees, useApi } from "@/hooks/useApi";
import { Check, X } from "lucide-react";
import { ErrorState, LoadingState } from "./states.jsx";
import Provenance from "./Provenance.jsx";

export default function BiasPanel() {
  const { status, data, error, retry } = useApi("/api/bias");

  if (status === "loading")
    return (
      <Card>
        <CardHeader>
          <CardTitle>Why the metric fails</CardTitle>
        </CardHeader>
        <CardContent>
          <LoadingState label="the demonstration" rows={4} />
        </CardContent>
      </Card>
    );
  if (status === "error") return <ErrorState error={error} retry={retry} />;

  const d = data.data;
  const rates = d.sweep.map((r) => pct(r.block_rate, 0));
  const best = d.sweep.reduce((a, b) => (b.true_net_rupees > a.true_net_rupees ? b : a));

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>The reported metric has no interior optimum</CardTitle>
          <CardDescription>
            <code className="font-mono text-xs">naive_saving</code> sums non-negative costs over the
            blocked set, so blocking one more order can only increase it. Its maximum is “block
            everything”. That follows from the metric's definition — it holds for any population,
            base rate, margin, or risk model.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-7">
          {/* Two plots sharing an x-axis rather than two scales on one plot. The ranges differ by
              15x, so a shared scale would flatten the truth line into a straight edge -- which is
              exactly the misreading this project is about. */}
          <figure className="space-y-1.5">
            <figcaption className="flex items-baseline gap-2 text-sm">
              <span className="size-2 rounded-full bg-[--color-series-2]" aria-hidden="true" />
              <span className="font-medium">What the dashboard reports</span>
              <span className="text-muted-foreground">rises without limit</span>
            </figcaption>
            <Chart
              values={d.sweep.map((r) => r.dashboard_rupees)}
              labels={rates}
              color="var(--color-series-2)"
              format={compactRupees}
              height={150}
              ariaLabel="Reported savings rising monotonically as the block rate increases"
            />
          </figure>

          <figure className="space-y-1.5">
            <figcaption className="flex items-baseline gap-2 text-sm">
              <span className="size-2 rounded-full bg-[--color-series-1]" aria-hidden="true" />
              <span className="font-medium">What actually happened</span>
              <span className="text-muted-foreground">
                peaks at {pct(best.block_rate, 0)}, then falls through zero
              </span>
            </figcaption>
            <Chart
              values={d.sweep.map((r) => r.true_net_rupees)}
              labels={rates}
              color="var(--color-series-1)"
              format={compactRupees}
              height={150}
              zeroLine
              ariaLabel="True net value peaking then falling below zero as the block rate increases"
            />
            <p className="pl-[52px] text-xs text-muted-foreground">block rate</p>
          </figure>

          <p className="text-sm leading-relaxed text-muted-foreground">
            A merchant optimising the reported number is led past the optimum, destroying{" "}
            <span className="font-medium text-fail">
              {rupees(d.value_destroyed_following_dashboard)}
            </span>{" "}
            of real value while the reported figure grows{" "}
            <span className="font-medium text-foreground">
              {d.dashboard_growth_multiple.toFixed(1)}×
            </span>
            .
          </p>
          <Provenance envelope={data} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recovering the truth from a decision log</CardTitle>
          <CardDescription>
            Estimating the RTO rate among orders the policy would block, using only what production
            could record. The direct method is what most engineers reach for first.
          </CardDescription>
        </CardHeader>
        <CardContent className="px-0 pb-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-6">Method</TableHead>
                <TableHead className="text-right">Estimate</TableHead>
                <TableHead className="text-right">95% interval</TableHead>
                <TableHead className="pr-6 text-right">Covers truth</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow className="bg-muted/40">
                <TableCell className="pl-6 font-medium">truth (oracle)</TableCell>
                <TableCell className="tnum text-right font-medium">{d.truth_rate.toFixed(4)}</TableCell>
                <TableCell className="text-right text-muted-foreground">—</TableCell>
                <TableCell className="pr-6 text-right text-muted-foreground">—</TableCell>
              </TableRow>
              {Object.entries(d.estimators).map(([name, e]) => {
                const covers = e.ci_low <= d.truth_rate && d.truth_rate <= e.ci_high;
                return (
                  <TableRow key={name}>
                    <TableCell className="pl-6 font-medium">{name}</TableCell>
                    <TableCell className="tnum text-right">{e.value.toFixed(4)}</TableCell>
                    <TableCell className="tnum text-right text-muted-foreground">
                      {e.ci_low.toFixed(4)} – {e.ci_high.toFixed(4)}
                    </TableCell>
                    <TableCell className="pr-6 text-right">
                      <Badge variant={covers ? "pass" : "fail"}>
                        {covers ? <Check aria-hidden="true" className="size-3" /> : <X aria-hidden="true" className="size-3" />}
                        {covers ? "yes" : "no"}
                      </Badge>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
          <p className="px-6 py-4 text-sm leading-relaxed text-muted-foreground">
            The direct method's interval is roughly 30× narrower than doubly-robust's and does not
            contain the truth. Confident, and wrong.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
