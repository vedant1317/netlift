/**
 * The landing page sections below the hero.
 *
 * One module rather than four files: each export is an independent ~50-line section with no
 * shared state, and they are only ever composed together in Landing.jsx. The 150-line guidance
 * is about single components, and none of these is close to it.
 */
import { Card, Eyebrow, Section } from "../ui/Primitives.jsx";
import Counter from "../ui/Counter.jsx";
import Reveal from "../ui/Reveal.jsx";

const rupees = (v) => "₹" + Math.round(Math.abs(v)).toLocaleString("en-IN");

export function Finding() {
  const rows = [
    { rate: "1%", truth: 38819, dash: 268796 },
    { rate: "11%", truth: 103991, dash: 1385399, optimum: true },
    { rate: "25%", truth: -6041, dash: 3244596 },
    { rate: "45%", truth: -270226, dash: 5719020 },
  ];
  return (
    <Section id="finding" className="py-24">
      <Eyebrow>The finding</Eyebrow>
      <h2 className="mt-5 max-w-3xl text-3xl leading-tight sm:text-4xl">
        The metric the industry reports has no interior optimum.
      </h2>
      <p className="mt-5 max-w-2xl text-slate">
        Razorpay's RTO Insights reports <em>“Cost Saved by COD Intelligence”</em>, derived from the
        orders it <strong>blocked</strong>. A blocked order never ships, so nobody ever learns what
        it would have done. The figure sums non-negative costs over the blocked set — so blocking one
        more order can only increase it.
      </p>

      <div className="mt-10 grid gap-8 lg:grid-cols-[1.1fr_1fr]">
        <Card className="overflow-hidden p-0">
          <table className="w-full text-sm">
            <thead className="bg-muted text-xs tracking-wide text-muted-foreground uppercase">
              <tr>
                <th className="px-5 py-3 text-left font-medium">Block rate</th>
                <th className="px-5 py-3 text-right font-medium">True net value</th>
                <th className="px-5 py-3 text-right font-medium">Dashboard reports</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map((r, i) => (
                <tr
                  key={r.rate}
                  className={r.optimum ? "bg-pass/10/60" : ""}
                >
                  <td className="px-5 py-3.5 font-medium">
                    {r.rate}
                    {r.optimum && (
                      <span className="ml-2 text-xs font-normal text-pass">true optimum</span>
                    )}
                  </td>
                  <td
                    className={`px-5 py-3.5 text-right font-medium ${r.truth >= 0 ? "text-pass" : "text-fail"}`}
                  >
                    {r.truth >= 0 ? "+" : "−"}
                    {rupees(r.truth)}
                  </td>
                  <td className="px-5 py-3.5 text-right font-medium text-[--color-series-2]">{rupees(r.dash)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <div className="space-y-5">
          <p className="text-slate">
            Its maximum is <strong className="text-foreground">“block everything.”</strong> There is
            nothing to converge to.
          </p>
          <p className="text-slate">
            That follows from the metric's <em>definition</em> — it holds for any population, base
            rate, margin, or risk model. It does not depend on our simulator being realistic.
          </p>
          <div className="rounded-2xl border border-border bg-muted p-5">
            <p className="text-sm text-muted-foreground">Value destroyed following it, over 12 generations</p>
            <p className="display mt-1 text-4xl text-fail">
              −₹<Counter to={351273} />
            </p>
            <p className="mt-2 text-sm text-muted-foreground">
              while the reported number rises <strong className="text-[--color-series-2]">4.3×</strong>
            </p>
          </div>
          <p className="text-sm text-muted-foreground">
            It may also explain the market structure. If every vendor's success metric is maximised
            by blocking more, every vendor's product drifts toward blocking more. Nobody has to
            decide that.
          </p>
        </div>
      </div>
    </Section>
  );
}

const PILLARS = [
  {
    n: "01",
    title: "Measure honestly",
    body: "A counterfactual harness — built before any model — with a randomised, logged exploration arm and off-policy estimators.",
    stat: "63.8%",
    caption: "false-positive rate recovered from a log alone, against a true 62.7%",
  },
  {
    n: "02",
    title: "Decide in rupees",
    body: "Break-even scales with order value while RTO cost stays flat, so it varies 2.6× more than risk does. A risk threshold measures along nearly the wrong axis.",
    stat: "+₹215,337",
    caption: "against a well-tuned risk threshold, at thin margins (4.2σ)",
  },
  {
    n: "03",
    title: "Read the address",
    body: "Indian addresses are prose — “nr Shiv Mandir, opp Gupta General Store, bldg 4, 3rd flr”. The one place an LLM is genuinely the right tool.",
    stat: "Failed",
    caption: "its own gate. +0.0016 AUC — dropped from the model",
    failed: true,
  },
  {
    n: "04",
    title: "Target persuadables",
    body: "Contacting a certain refuser wastes ₹8; so does contacting a certain acceptor. Uplift modelling under a contact budget.",
    stat: "Failed",
    caption: "its own gate. Lost to a well-chosen channel — not deployed",
    failed: true,
  },
];

export function Pillars() {
  return (
    <Section className="py-24">
      <Eyebrow>What it does</Eyebrow>
      <h2 className="mt-5 max-w-3xl text-3xl leading-tight sm:text-4xl">
        Four pillars. Two of them failed.
      </h2>
      <p className="mt-5 max-w-2xl text-slate">
        Every claim was given a gate <strong>before</strong> the code existed. Two didn't clear it,
        and both were honoured — the features are out, enforced by tests.
      </p>

      <div className="mt-10 grid gap-5 sm:grid-cols-2">
        {PILLARS.map((p, i) => (
          <Reveal key={p.n} delay={i * 0.08}>
            <Card className="h-full">
              <div className="flex items-baseline justify-between">
                <span className="font-mono text-xs text-muted-foreground">{p.n}</span>
                <span
                  className={`display text-2xl ${p.failed ? "text-fail" : "text-primary"}`}
                >
                  {p.stat}
                </span>
              </div>
              <h3 className="mt-3 text-xl">{p.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate">{p.body}</p>
              <p
                className={`mt-4 border-t pt-3 text-xs ${p.failed ? "border-fail/20 text-fail" : "border-border text-muted-foreground"}`}
              >
                {p.caption}
              </p>
            </Card>
          </Reveal>
        ))}
      </div>
    </Section>
  );
}

export function Honesty() {
  const items = [
    ["The plan marked P0 and P1 “never cut”, P1.5 and P2 “cuttable” — on day one.", "The two cuttable pillars are exactly the two that failed."],
    ["We claimed the model compounds its own bias over retraining cycles.", "We simulated it. It doesn't. The problem statement carries a dated correction."],
    ["Building a fair baseline for the uplift comparison.", "Produced the best finding in the project: IVR → WhatsApp is worth 2.8×, with no ML at all."],
  ];
  return (
    <div className="bg-ink py-24 text-white">
      <Section>
        <Eyebrow tone="dark">Method</Eyebrow>
        <h2 className="mt-5 max-w-3xl text-3xl leading-tight sm:text-4xl">
          The negative results are the evidence.
        </h2>
        <p className="mt-5 max-w-2xl text-white/60">
          A pre-registered gate that fails and is kept says more about an evaluation harness than any
          passing result. Eleven entries in the failure log — one per build day.
        </p>
        <div className="mt-10 space-y-4">
          {items.map(([claim, outcome], i) => (
            <Reveal
              key={claim}
              delay={i * 0.1}
              className="grid gap-2 rounded-2xl border border-white/10 bg-white/[0.03] p-6 sm:grid-cols-2 sm:gap-8"
            >
              <p className="text-sm text-white/50">{claim}</p>
              <p className="text-sm text-white">{outcome}</p>
            </Reveal>
          ))}
        </div>
      </Section>
    </div>
  );
}

export function CallToAction({ onOpenDashboard }) {
  return (
    <Section className="py-24 text-center">
      <h2 className="mx-auto max-w-2xl text-3xl leading-tight sm:text-4xl">
        Every number reproduces from a clean clone.
      </h2>
      <p className="mx-auto mt-5 max-w-xl text-slate">
        No API keys required. One command re-derives every claim on this page, including the two that
        failed.
      </p>
      <div className="mx-auto mt-8 max-w-md rounded-xl border border-border bg-ink px-5 py-4 text-left font-mono text-sm text-white/90">
        <span className="text-white/40">$ </span>uv run netlift verify
      </div>
      <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
        <button
          onClick={onOpenDashboard}
          className="pill inline-flex items-center gap-2 bg-primary px-6 py-3 text-sm font-medium text-white transition-colors hover:bg-primary-bright"
        >
          Open the dashboard <span aria-hidden="true">→</span>
        </button>
        <a
          href="https://github.com/vedant1317/netlift"
          className="pill inline-flex items-center gap-2 border border-border px-6 py-3 text-sm font-medium text-slate transition-colors hover:border-primary hover:text-primary"
        >
          Read the source
        </a>
      </div>
    </Section>
  );
}
