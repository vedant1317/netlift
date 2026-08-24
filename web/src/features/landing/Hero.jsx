import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import Divergence from "./Divergence.jsx";
import HeroIllustration from "./HeroIllustration.jsx";

export default function Hero({ onOpenDashboard }) {
  return (
    <header className="relative overflow-hidden bg-navy text-white">
      {/* Background photograph. Pre-tinted to the brand navy and pre-darkened at build time
          rather than dimmed with an overlay here: baking it in means one decode, no stacking
          context, and a measured 16:1 contrast under the headline instead of a hopeful guess.
          Decorative, so alt="" — the illustration beside it carries the meaning. */}
      <picture>
        <source srcSet="/img/hero-warehouse.webp" type="image/webp" />
        <img
          src="/img/hero-warehouse.jpg"
          alt=""
          aria-hidden="true"
          fetchPriority="high"
          decoding="async"
          className="pointer-events-none absolute inset-0 size-full object-cover object-center select-none"
        />
      </picture>

      <nav className="relative mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <span className="font-display text-[17px] font-medium tracking-tight">NetLift</span>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" asChild className="text-white/60 hover:bg-white/10 hover:text-white">
            <a href="https://github.com/vedant1317/netlift">GitHub</a>
          </Button>
          <Button
            size="sm"
            onClick={onOpenDashboard}
            className="bg-white/10 text-white hover:bg-white/15"
          >
            Dashboard
          </Button>
        </div>
      </nav>

      <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-6 pt-14 pb-20 lg:grid-cols-[1.05fr_.95fr] lg:gap-16 lg:pt-20">
        <div className="animate-[rise_.7s_ease-out]">
          <span className="inline-flex items-center rounded-md border border-white/15 px-2.5 py-1 text-xs text-white/60">
            Razorpay AI Buildathon · Track 02
          </span>

          <h1 className="mt-6 text-[38px] leading-[1.06] tracking-[-0.03em] sm:text-[52px]">
            Everyone ships a risk score.
            <span className="block text-white/45">We ship the decision.</span>
          </h1>

          <p className="mt-6 max-w-lg text-[17px] leading-relaxed text-white/55">
            Indian COD loses ~26% of orders to RTO. Every product in this market blocks the risky
            ones — and measures itself with a number that can only go up.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Button onClick={onOpenDashboard} className="bg-white text-navy hover:bg-white/90">
              See the evidence
              <ArrowRight aria-hidden="true" />
            </Button>
            <Button
              variant="ghost"
              asChild
              className="text-white/70 hover:bg-white/10 hover:text-white"
            >
              <a href="#finding">Read the finding</a>
            </Button>
          </div>
        </div>

        <div className="animate-[rise_.9s_ease-out]">
          <HeroIllustration className="w-full max-w-[460px] lg:max-w-none" />
        </div>
      </div>

      <div className="relative mx-auto max-w-6xl px-6 pb-20">
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-6 sm:p-8">
          <div className="mb-6 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h2 className="text-[15px] font-medium text-white">
              Twelve retraining generations, two operators
            </h2>
            <p className="text-sm text-white/45">
              Same model, same data, same merchant — only the number on their screen differs.
            </p>
          </div>
          <Divergence />
        </div>
      </div>
    </header>
  );
}
