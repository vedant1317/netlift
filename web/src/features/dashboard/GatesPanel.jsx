import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useApi } from "@/hooks/useApi";
import { EmptyState, ErrorState, LoadingState } from "./states.jsx";
import { comparisonsOf } from "./GateDifference.jsx";
import GateItem from "./GateItem.jsx";

/**
 * The gates screen exists to show the failures.
 *
 * A gate used to be reported as a scalar against a threshold. It is an interval: each comparison
 * is a paired t-test across independent worlds (ADR-0009), so what a reader needs to see is where
 * the interval sits relative to zero and how few worlds are behind it.
 */
export default function GatesPanel() {
  const { status, data, error, retry } = useApi("/api/gates");

  if (status === "loading")
    return (
      <Card>
        <CardHeader>
          <CardTitle>Gates</CardTitle>
        </CardHeader>
        <CardContent>
          <LoadingState label="the gates" rows={5} />
        </CardContent>
      </Card>
    );
  if (status === "error") return <ErrorState error={error} retry={retry} />;

  const gates = data.data.gates ?? [];
  const failed = gates.filter((g) => g.passed === false).length;
  const plotted = gates.filter((g) => comparisonsOf(g).length > 0).length;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Every claim was given a gate before it was built</CardTitle>
        <CardDescription>
          {gates.length} gates, set before the code existed. {failed} of them were falsified, and
          every falsified gate was honoured — the feature was cut, not the gate. Two pillars are
          reported here as negative results for exactly that reason.
        </CardDescription>
        {plotted > 0 && (
          <CardDescription>
            A gate is an interval, not a threshold. Each comparison is a paired t-test on the
            per-world difference between the two arms: the filled dot is the mean, the bar is its
            95% confidence interval, the ticks below it are the individual worlds, and the
            dashed line is no difference at all.
          </CardDescription>
        )}
      </CardHeader>
      <CardContent className="pt-0">
        {gates.length === 0 ? (
          <EmptyState message="No gates recorded." />
        ) : (
          <ul className="divide-y divide-border">
            {gates.map((gate, i) => (
              <GateItem key={gate.id ?? i} gate={gate} index={i} />
            ))}
          </ul>
        )}
        <p className="mt-5 border-t border-border pt-4 text-sm text-muted-foreground">
          {data.data.note}
        </p>
      </CardContent>
    </Card>
  );
}
