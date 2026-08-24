import Divergence from "./Divergence.jsx";
import Reveal from "@/components/ui/Reveal.jsx";
import SectionHeading from "./SectionHeading.jsx";

export default function FeedbackLoop() {
  return (
    <section className="bg-navy text-white">
      <div className="mx-auto max-w-6xl px-6 py-24">
        <Reveal>
          <div className="max-w-2xl">
            <p className="text-xs font-medium tracking-wide text-white/45 uppercase">
              What it does over time
            </p>
            <h2 className="mt-3 text-[28px] leading-[1.15] sm:text-[34px]">
              Twelve retraining generations, two operators.
            </h2>
            <p className="mt-4 text-[15px] leading-relaxed text-white/55">
              Same model, same data, same merchant. The only difference is which number is on their
              screen. One raises the block rate whenever the reported figure improves — and it always
              improves.
            </p>
          </div>
        </Reveal>

        <Reveal delay={0.08} className="mt-12">
          <Divergence />
        </Reveal>

        <Reveal delay={0.16}>
          <p className="mt-10 max-w-2xl text-[15px] leading-relaxed text-white/55">
            The dial goes 18% to 78% and never once turns back.{" "}
            <span className="font-medium text-white">₹351,273 destroyed</span> — while the operator
            watching an honest ledger sees their own reported savings <em>fall by 90%</em> on the way
            to ending up 14× better off. Following the reported number and following the truth are
            anti-correlated.
          </p>
        </Reveal>
      </div>
    </section>
  );
}
