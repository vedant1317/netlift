import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { pct, rupees, useApi } from "@/hooks/useApi";
import { cn } from "@/lib/utils";
import { EmptyState, ErrorState, LoadingState } from "./states.jsx";

const ACTION = {
  block: { label: "Block", tone: "text-fail", bar: "bg-fail" },
  ship_cod: { label: "Ship COD", tone: "text-pass", bar: "bg-pass" },
  prepaid_offer: { label: "Prepaid offer", tone: "text-[--color-series-2]", bar: "bg-[--color-series-2]" },
};

/** Risk plotted against this order's OWN break-even. The marker moves per order; that is the point. */
function RiskBar({ risk, breakeven, action }) {
  const scale = Math.max(risk, breakeven) * 1.5 || 1;
  return (
    <div className="relative h-2 w-full" aria-hidden="true">
      <div className="absolute inset-x-0 top-[3px] h-1.5 rounded-full bg-muted" />
      <div
        className={cn(
          "absolute top-[3px] h-1.5 rounded-full transition-[width] duration-500 ease-out",
          ACTION[action].bar,
        )}
        style={{ width: `${Math.min((risk / scale) * 100, 100)}%` }}
      />
      {/* The threshold this order is judged against. It sits somewhere different on every row --
          which is precisely what a single risk bucket cannot express. */}
      <div
        className="absolute top-0 h-2 w-px bg-foreground"
        style={{ left: `${Math.min((breakeven / scale) * 100, 100)}%` }}
      />
    </div>
  );
}

export default function QueuePanel() {
  const { status, data, error, retry } = useApi("/api/queue?limit=30");

  if (status === "loading")
    return (
      <Card>
        <CardHeader>
          <CardTitle>Live decision queue</CardTitle>
        </CardHeader>
        <CardContent>
          <LoadingState label="the queue" rows={5} />
        </CardContent>
      </Card>
    );
  if (status === "error") return <ErrorState error={error} retry={retry} />;

  const orders = data.orders ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Live decision queue</CardTitle>
        <CardDescription>
          Computed per order, now. Margin {pct(data.margin_rate, 0)}, exploration{" "}
          {pct(data.epsilon, 0)}. A risk bucket cannot produce these sentences — that is the
          product.
        </CardDescription>
      </CardHeader>
      <CardContent className="pt-0">
        {orders.length === 0 ? (
          <EmptyState message="No orders in the queue." />
        ) : (
          <ul className="divide-y divide-border">
            {orders.map((o, i) => (
              <li
                key={o.order_id}
                className="animate-[rise_.35s_ease-out] py-4"
                style={{ animationDelay: `${Math.min(i * 22, 400)}ms` }}
              >
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
                  <span className="tnum text-xs text-muted-foreground">#{o.order_id}</span>
                  <span className="tnum text-[15px] font-medium">{rupees(o.order_value)}</span>
                  <span className={cn("text-sm font-medium", ACTION[o.action].tone)}>
                    {ACTION[o.action].label}
                  </span>
                  {o.explored && (
                    <Badge variant="outline">exploration · π {o.propensity.toFixed(2)}</Badge>
                  )}
                  <span className="tnum ml-auto text-xs text-muted-foreground">
                    {pct(o.p_rto, 0)} risk · {pct(o.breakeven, 0)} break-even
                  </span>
                </div>
                <div className="mt-2.5">
                  <RiskBar risk={o.p_rto} breakeven={o.breakeven} action={o.action} />
                </div>
                <p className="mt-2.5 text-sm leading-relaxed text-muted-foreground">
                  {o.justification}
                </p>
                {o.address_note && (
                  <p className="mt-1 text-xs text-muted-foreground/80">
                    {o.address_note} — explainability only, not in the model (ADR-0007)
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
