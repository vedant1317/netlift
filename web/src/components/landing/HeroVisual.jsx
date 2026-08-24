/**
 * The hero visual: the product's actual output, not decoration.
 *
 * Two orders at nearly identical risk and opposite verdicts, because break-even scales with order
 * value while RTO cost stays flat. That contrast is the whole argument for per-order decisioning,
 * and it reads in about two seconds -- which no chart here manages.
 */

const ORDERS = [
  {
    id: "8412",
    value: "₹398",
    risk: 0.17,
    breakeven: 0.14,
    verdict: "Block",
    tone: "fail",
    line: "Shipping loses ₹8 in expectation.",
  },
  {
    id: "3663",
    value: "₹4,526",
    risk: 0.3,
    breakeven: 0.67,
    verdict: "Ship COD",
    tone: "pass",
    line: "Shipping earns ₹248 in expectation.",
  },
];

function Row({ order }) {
  const scale = Math.max(order.risk, order.breakeven) * 1.45;
  return (
    <div className="px-5 py-4">
      <div className="flex items-baseline gap-3">
        <span className="tnum text-[11px] text-white/35">#{order.id}</span>
        <span className="tnum text-[15px] font-medium text-white">{order.value}</span>
        <span
          className={`ml-auto text-[13px] font-medium ${
            order.tone === "fail" ? "text-[#ff8a80]" : "text-[#6ee7a8]"
          }`}
        >
          {order.verdict}
        </span>
      </div>

      <div className="relative mt-3 h-1.5 w-full overflow-hidden rounded-full bg-white/10">
        <div
          className={`h-full rounded-full ${order.tone === "fail" ? "bg-[#ff8a80]" : "bg-[#6ee7a8]"}`}
          style={{ width: `${(order.risk / scale) * 100}%` }}
        />
        <div
          className="absolute top-0 h-full w-0.5 bg-white/70"
          style={{ left: `${(order.breakeven / scale) * 100}%` }}
        />
      </div>

      <div className="tnum mt-2 flex items-center gap-3 text-[11px] text-white/40">
        <span>{Math.round(order.risk * 100)}% risk</span>
        <span className="text-white/25">·</span>
        <span>{Math.round(order.breakeven * 100)}% break-even</span>
      </div>
      <p className="mt-2 text-[13px] leading-snug text-white/60">{order.line}</p>
    </div>
  );
}

export default function HeroVisual() {
  return (
    <figure className="w-full">
      <div className="overflow-hidden rounded-xl border border-white/10 bg-white/[0.04]">
        <div className="flex items-center gap-2 border-b border-white/10 px-5 py-3">
          <span className="text-[13px] font-medium text-white/80">Live decision queue</span>
          <span className="ml-auto flex items-center gap-1.5 text-[11px] text-white/40">
            <span className="size-1.5 rounded-full bg-[#6ee7a8]" aria-hidden="true" />
            10% margin
          </span>
        </div>
        <div className="divide-y divide-white/[0.07]">
          {ORDERS.map((o) => (
            <Row key={o.id} order={o} />
          ))}
        </div>
        <div className="border-t border-white/10 bg-white/[0.02] px-5 py-3">
          <p className="text-[12px] leading-snug text-white/45">
            Nearly the same risk. Opposite calls — because break-even tracks order value while RTO
            cost stays flat.
          </p>
        </div>
      </div>
      <figcaption className="sr-only">
        Two orders at similar RTO risk receiving opposite decisions, because each order's break-even
        point differs with its value.
      </figcaption>
    </figure>
  );
}
