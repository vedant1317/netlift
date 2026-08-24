import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import Reveal from "@/components/ui/Reveal.jsx";

export default function Close({ onOpenDashboard }) {
  return (
    <section className="mx-auto max-w-6xl px-6 py-24">
      <Reveal className="mx-auto max-w-xl text-center">
        <h2 className="text-[28px] leading-[1.15] sm:text-[34px]">
          Every number reproduces from a clean clone.
        </h2>
        <p className="mt-4 text-[15px] leading-relaxed text-slate">
          No API keys required. One command re-derives every claim on this page, including the two
          that failed.
        </p>

        <div className="mt-8 rounded-lg border border-border bg-ink px-5 py-4 text-left">
          <code className="font-mono text-sm text-white/90">
            <span className="text-white/40">$ </span>uv run netlift verify
          </code>
        </div>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Button onClick={onOpenDashboard}>
            Open the dashboard
            <ArrowRight aria-hidden="true" />
          </Button>
          <Button variant="outline" asChild>
            <a href="https://github.com/vedant1317/netlift">Read the source</a>
          </Button>
        </div>
      </Reveal>
    </section>
  );
}
