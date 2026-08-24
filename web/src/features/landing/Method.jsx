import Reveal from "@/components/ui/Reveal.jsx";

const ROWS = [
  {
    claim: "The plan marked P0 and P1 “never cut”, P1.5 and P2 “cuttable” — on day one.",
    outcome: "The two cuttable pillars are exactly the two that failed.",
  },
  {
    claim: "We claimed the model compounds its own bias over retraining cycles.",
    outcome:
      "We simulated it. It doesn't — ±0.01 AUC over eight generations. The problem statement carries a dated correction rather than a quiet edit.",
  },
  {
    claim: "Building a fair baseline for the uplift comparison.",
    outcome:
      "Produced the best finding in the project: switching confirmation calls IVR → WhatsApp is worth 2.8×, with no machine learning at all.",
  },
];

export default function Method() {
  return (
    <section className="bg-ink text-white">
      <div className="mx-auto max-w-6xl px-6 py-24">
        <Reveal>
          <div className="max-w-2xl">
            <p className="text-xs font-medium tracking-wide text-white/45 uppercase">Method</p>
            <h2 className="mt-3 text-[28px] leading-[1.15] sm:text-[34px]">
              The negative results are the evidence.
            </h2>
            <p className="mt-4 text-[15px] leading-relaxed text-white/55">
              A pre-registered gate that fails and is kept says more about an evaluation harness
              than any passing result. Eleven entries in the failure log — one per build day.
            </p>
          </div>
        </Reveal>

        <dl className="mt-12 space-y-px overflow-hidden rounded-lg border border-white/10">
          {ROWS.map((row, i) => (
            <Reveal
              key={row.claim}
              delay={i * 0.07}
              className="grid gap-2 bg-white/[0.03] px-6 py-6 sm:grid-cols-2 sm:gap-10"
            >
              <dt className="text-[15px] leading-relaxed text-white/45">{row.claim}</dt>
              <dd className="text-[15px] leading-relaxed text-white">{row.outcome}</dd>
            </Reveal>
          ))}
        </dl>
      </div>
    </section>
  );
}
