import { Button, Eyebrow } from "../ui/Primitives.jsx";
import Divergence from "./Divergence.jsx";

const rise = (delay) => ({
  className: "animate-[fadeIn_.8s_ease-out]",
  style: { animationDelay: `${delay}s` },
});

export default function Hero({ onOpenDashboard }) {
  return (
    <header className="relative overflow-hidden bg-rzp-navy text-white">
      <div className="grid-fade absolute inset-0" aria-hidden="true" />
      <div
        className="pointer-events-none absolute -top-40 left-1/2 h-[520px] w-[820px] -translate-x-1/2 rounded-full opacity-40 blur-[120px]"
        style={{ background: "radial-gradient(circle, #305eff 0%, transparent 70%)" }}
        aria-hidden="true"
      />

      <nav className="relative mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <div className="flex items-center gap-2.5">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-rzp-bright text-[15px] font-semibold">
            N
          </span>
          <span className="display text-lg">NetLift</span>
        </div>
        <div className="flex items-center gap-3">
          <a
            href="https://github.com/vedant1317/netlift"
            className="hidden text-sm text-white/60 transition-colors hover:text-white sm:block"
          >
            GitHub
          </a>
          <Button variant="ghost" onClick={onOpenDashboard}>
            Open dashboard
          </Button>
        </div>
      </nav>

      <div className="relative mx-auto max-w-6xl px-6 pt-16 pb-8 text-center">
        <div {...rise(0.05)}>
          <Eyebrow tone="dark">Razorpay AI Buildathon · Track 02</Eyebrow>
        </div>

        <h1
          {...rise(0.15)}
          className="animate-[fadeIn_.8s_ease-out] mx-auto mt-7 max-w-4xl text-4xl leading-[1.08] sm:text-6xl"
        >
          Everyone ships a risk score.
          <br />
          <span className="bg-gradient-to-r from-[#8ab4ff] to-[#c7d9ff] bg-clip-text text-transparent">
            We ship the decision.
          </span>
        </h1>

        <p
          {...rise(0.25)}
          className="animate-[fadeIn_.8s_ease-out] mx-auto mt-6 max-w-2xl text-lg text-white/60"
        >
          Indian COD loses ~26% of orders to RTO. Every product in this market blocks the risky
          ones — and measures itself with a number that can only go up.
        </p>

        <div
          {...rise(0.35)}
          className="animate-[fadeIn_.8s_ease-out] mt-8 flex flex-wrap items-center justify-center gap-3"
        >
          <Button onClick={onOpenDashboard}>
            See the evidence
            <span aria-hidden="true">→</span>
          </Button>
          <Button variant="ghost" as="a" href="#finding">
            Read the finding
          </Button>
        </div>
      </div>

      <div
        style={{ animationDelay: "0.5s" }}
        className="animate-[fadeIn_.9s_ease-out] relative mx-auto max-w-4xl px-6 pb-20"
      >
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 backdrop-blur-sm">
          <p className="mb-5 text-center text-sm text-white/50">
            Twelve retraining generations. Same model, same data, same merchant —
            <span className="text-white/80"> only the number on their screen differs.</span>
          </p>
          <Divergence />
        </div>
      </div>
    </header>
  );
}
