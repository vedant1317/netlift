import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function Hero({ onOpenDashboard }) {
  // min(88vh, 820px): the copy block is a fixed ~380px, so an uncapped 88vh kept adding empty
  // photograph to both ends as the window grew — 272px of dead frame below the buttons at 1050px
  // tall. The cap stops the hero growing past the point where the space reads as composition.
  // Height stays content-driven below the cap, so a short or narrow window grows instead of
  // clipping.
  return (
    <header className="relative flex min-h-[min(88vh,820px)] flex-col overflow-hidden bg-navy text-white">
      {/* Background photograph, pre-tinted and pre-darkened at build time rather than dimmed with
          a CSS overlay: one decode, no extra stacking context, and a measured contrast ratio.
          Decorative — the headline carries the meaning. */}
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

      {/* Out of flow, so the copy centres in the full hero rather than in the space the nav
          leaves behind. In flow it consumed 72px at the top and left the block sitting low. */}
      <nav className="absolute inset-x-0 top-0 z-10 mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-5">
        <span className="font-display text-[17px] font-medium tracking-tight">NetLift</span>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            asChild
            className="text-white/60 hover:bg-white/10 hover:text-white"
          >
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

      <div className="relative mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center px-6 py-24 text-center">
        <div className="animate-[rise_.7s_ease-out]">
          <span className="inline-flex items-center rounded-md border border-white/15 px-2.5 py-1 text-xs text-white/60">
            Razorpay AI Buildathon · Track 02
          </span>

          <h1 className="mt-7 text-[40px] leading-[1.05] tracking-[-0.032em] sm:text-[60px]">
            Everyone ships a risk score.
            <span className="block text-white/45">We ship the decision.</span>
          </h1>

          <p className="mx-auto mt-7 max-w-xl text-[17px] leading-relaxed text-white/60">
            Indian COD loses ~26% of orders to RTO. Every product in this market blocks the risky
            ones — and measures itself with a number that can only go up.
          </p>

          <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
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
      </div>
    </header>
  );
}
