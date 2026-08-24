import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useApi } from "@/hooks/useApi";
import { cn } from "@/lib/utils";
import { Check, X } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "./states.jsx";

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
  const failed = gates.filter((g) => !g.passed).length;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Every claim was given a gate before it was built</CardTitle>
        <CardDescription>
          {gates.length} gates, {failed} failed, {failed} honoured. Two pillars are reported as
          negative results because they did not clear a bar set before the code existed.
        </CardDescription>
      </CardHeader>
      <CardContent className="pt-0">
        {gates.length === 0 ? (
          <EmptyState message="No gates recorded." />
        ) : (
          <ul className="divide-y divide-border">
            {gates.map((g, i) => (
              <li
                key={g.id}
                className="animate-[rise_.35s_ease-out] py-4"
                style={{ animationDelay: `${i * 45}ms` }}
              >
                <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1.5">
                  <span className="font-mono text-xs text-muted-foreground">{g.id}</span>
                  <span className="text-sm font-medium">{g.claim}</span>
                  <Badge className="ml-auto" variant={g.passed ? "pass" : "fail"}>
                    {g.passed ? <Check className="size-3" aria-hidden="true" /> : <X className="size-3" aria-hidden="true" />}
                    {g.passed ? "not falsified" : "failed"}
                  </Badge>
                </div>
                <p className={cn("mt-2 text-sm leading-relaxed", g.passed ? "text-muted-foreground" : "text-foreground")}>
                  {g.detail}
                </p>
                <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-foreground">
                    {g.command}
                  </code>
                  <span>{g.reference}</span>
                </p>
              </li>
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
