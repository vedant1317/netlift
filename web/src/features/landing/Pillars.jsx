import { Badge } from "@/components/ui/badge";
import { Check, X } from "lucide-react";
import Reveal from "@/components/ui/Reveal.jsx";
import SectionHeading from "./SectionHeading.jsx";

const PILLARS = [
  {
    n: "01",
    title: "Measure honestly",
    body: "A counterfactual harness — built before any model — with a randomised, logged exploration arm and off-policy estimators.",
    result: "63.8%",
    note: "false-positive rate recovered from a decision log alone, against a true 62.7%",
  },
  {
    n: "02",
    title: "Decide in rupees",
    body: "Break-even scales with order value while RTO cost stays flat, so it varies 2.6× more than risk does. A risk threshold measures along nearly the wrong axis.",
    result: "+₹2,15,337",
    note: "against a well-tuned risk threshold at thin margins, 4.2σ",
  },
  {
    n: "03",
    title: "Read the address",
    body: "Indian addresses are prose — “nr Shiv Mandir, opp Gupta General Store, bldg 4, 3rd flr”. The one place in this project where an LLM is the right tool.",
    result: "Failed its gate",
    note: "+0.0016 AUC and +₹508 ± 1,931 of decision value. A one-line regex beat it — dropped from the model",
    failed: true,
  },
  {
    n: "04",
    title: "Target persuadables",
    body: "Contacting a certain refuser wastes ₹8; so does contacting a certain acceptor. Uplift modelling under a contact budget.",
    result: "Failed its gate",
    note: "lost to propensity targeting with a well-chosen channel — not deployed",
    failed: true,
  },
];

export default function Pillars() {
  return (
    <section className="border-t border-border">
      <div className="mx-auto max-w-6xl px-6 py-24">
        <Reveal>
          <SectionHeading eyebrow="What it does" title="Four pillars. Two of them failed.">
            <p>
              Every claim was given a gate <strong className="font-medium text-foreground">before</strong>{" "}
              the code existed. Two did not clear it, and both were honoured — the features are out,
              enforced by tests.
            </p>
          </SectionHeading>
        </Reveal>

        <dl className="mt-12 grid gap-x-16 gap-y-10 sm:grid-cols-2">
          {PILLARS.map((p, i) => (
            <Reveal key={p.n} delay={i * 0.06}>
              <div className="border-t border-border pt-5">
                <div className="flex items-baseline gap-3">
                  <span className="tnum text-xs text-muted-foreground">{p.n}</span>
                  <dt className="text-[17px] font-medium">{p.title}</dt>
                  <Badge className="ml-auto" variant={p.failed ? "fail" : "default"}>
                    {p.failed ? <X className="size-3" aria-hidden="true" /> : <Check className="size-3" aria-hidden="true" />}
                    {p.result}
                  </Badge>
                </div>
                <dd className="mt-3 text-[15px] leading-relaxed text-slate">{p.body}</dd>
                <dd className="mt-3 text-sm text-muted-foreground">{p.note}</dd>
              </div>
            </Reveal>
          ))}
        </dl>
      </div>
    </section>
  );
}
