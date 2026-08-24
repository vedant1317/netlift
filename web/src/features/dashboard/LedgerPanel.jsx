import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { pct, rupees, useApi } from "@/hooks/useApi";
import { ErrorState, LoadingState } from "./states.jsx";
import Metric from "./Metric.jsx";
import Provenance from "./Provenance.jsx";

export default function LedgerPanel() {
  const { status, data, error, retry } = useApi("/api/ledger");

  if (status === "loading")
    return (
      <Card>
        <CardHeader>
          <CardTitle>The ledger</CardTitle>
        </CardHeader>
        <CardContent>
          <LoadingState label="the ledger" />
        </CardContent>
      </Card>
    );
  if (status === "error") return <ErrorState error={error} retry={retry} />;

  const d = data.data;
  const est = d.estimated;
  const truth = d.oracle;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>The four-number ledger</CardTitle>
          <CardDescription>
            {d.n_orders.toLocaleString("en-IN")} orders, {d.n_blocked.toLocaleString("en-IN")}{" "}
            blocked. Recovered by doubly-robust estimation from a decision log alone — no
            counterfactuals, because nobody has those.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
            <Metric
              label="Returns genuinely averted"
              value={Math.round(est.returns_averted).toLocaleString("en-IN")}
              detail={`actual ${truth.returns_averted.toLocaleString("en-IN")}`}
            />
            <Metric
              label="Genuine orders suppressed"
              tone="fail"
              value={Math.round(est.orders_suppressed).toLocaleString("en-IN")}
              detail={`actual ${truth.orders_suppressed.toLocaleString("en-IN")}`}
            />
            <Metric
              label="False-positive rate"
              tone="fail"
              value={pct(est.false_positive_rate)}
              detail={`${pct(est.fpr_ci[0])} – ${pct(est.fpr_ci[1])} · actual ${pct(truth.false_positive_rate)}`}
            />
            <Metric
              label="Net vs shipping everything"
              tone={est.net_rupees >= 0 ? "pass" : "fail"}
              value={rupees(est.net_rupees)}
              detail={`${rupees(est.net_ci[0])} – ${rupees(est.net_ci[1])}`}
            />
          </dl>
          <Provenance envelope={data} className="mt-7" />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>What the dashboard would report instead</CardTitle>
          <CardDescription>
            Derived from blocked orders. A blocked order never ships, so none of its outcome is
            observable.
          </CardDescription>
        </CardHeader>
        <CardContent className="px-0 pb-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-6">Metric</TableHead>
                <TableHead className="text-right">Rupees</TableHead>
                <TableHead className="pr-6">What it assumes</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {d.dashboard_metric.map((m) => (
                <TableRow key={m.variant}>
                  <TableCell className="pl-6 font-medium">{m.variant}</TableCell>
                  <TableCell className="tnum text-right font-medium text-[--color-series-2]">
                    {rupees(m.rupees)}
                  </TableCell>
                  <TableCell className="pr-6 text-muted-foreground">{m.description}</TableCell>
                </TableRow>
              ))}
              <TableRow className="bg-muted/40">
                <TableCell className="pl-6 font-medium">truth (oracle)</TableCell>
                <TableCell
                  className={`tnum text-right font-medium ${truth.net_rupees >= 0 ? "text-pass" : "text-fail"}`}
                >
                  {rupees(truth.net_rupees)}
                </TableCell>
                <TableCell className="pr-6 text-muted-foreground">
                  counterfactuals, visible only in simulation
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
