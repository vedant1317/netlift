import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { rupees } from "@/hooks/useApi";
import Counter from "@/components/ui/Counter.jsx";
import Reveal from "@/components/ui/Reveal.jsx";
import SectionHeading from "./SectionHeading.jsx";

const SWEEP = [
  { rate: "1%", truth: 38819, reported: 268796 },
  { rate: "11%", truth: 103991, reported: 1385399, optimum: true },
  { rate: "25%", truth: -6041, reported: 3244596 },
  { rate: "45%", truth: -270226, reported: 5719020 },
];

export default function Finding() {
  return (
    <section id="finding" className="mx-auto max-w-6xl px-6 pt-16 pb-24">
      <Reveal>
        <SectionHeading eyebrow="The finding" title="The reported metric has no interior optimum.">
          <p>
            Razorpay's RTO Insights reports <em>“Cost Saved by COD Intelligence”</em>, derived from
            the orders it <strong className="font-medium text-foreground">blocked</strong>. A blocked
            order never ships, so nobody ever learns what it would have done.
          </p>
          <p>
            The figure sums non-negative costs over the blocked set, so blocking one more order can
            only increase it. Its maximum is “block everything.”
          </p>
        </SectionHeading>
      </Reveal>

      <div className="mt-12 grid gap-x-16 gap-y-10 lg:grid-cols-[1.15fr_1fr]">
        <Reveal delay={0.05}>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Block rate</TableHead>
                <TableHead className="text-right">True net value</TableHead>
                <TableHead className="text-right">Dashboard reports</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {SWEEP.map((r) => (
                <TableRow key={r.rate}>
                  <TableCell className="font-medium">
                    {r.rate}
                    {r.optimum && (
                      <span className="ml-2 text-xs font-normal text-muted-foreground">
                        true optimum
                      </span>
                    )}
                  </TableCell>
                  <TableCell
                    className={`tnum text-right font-medium ${r.truth >= 0 ? "text-pass" : "text-fail"}`}
                  >
                    {rupees(r.truth, { sign: true })}
                  </TableCell>
                  <TableCell className="tnum text-right font-medium text-[--color-series-2]">
                    {rupees(r.reported)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <p className="mt-4 text-sm text-muted-foreground">
            Measured at a 10% contribution margin, where blocking genuinely earns money.
          </p>
        </Reveal>

        <Reveal delay={0.12} className="space-y-8">
          <div>
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
              Value destroyed following it
            </p>
            <p className="hero-figure display mt-2 text-[44px] leading-none text-fail">
              −₹<Counter to={351273} />
            </p>
            <p className="mt-2 text-sm text-muted-foreground">
              over twelve retraining generations, while the reported number rises{" "}
              <span className="font-medium text-foreground">4.3×</span>
            </p>
          </div>
          <p className="text-[15px] leading-relaxed text-slate">
            That follows from the metric's <em>definition</em>. It holds for any population, base
            rate, margin, or risk model — it does not depend on our simulator being realistic.
          </p>
          <p className="text-[15px] leading-relaxed text-slate">
            It may also explain the market structure. If every vendor's success metric is maximised
            by blocking more, every vendor's product drifts toward blocking more. Nobody has to
            decide that.
          </p>
        </Reveal>
      </div>
    </section>
  );
}
