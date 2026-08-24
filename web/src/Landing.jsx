import Hero from "./components/landing/Hero.jsx";
import { CallToAction, Finding, Honesty, Pillars } from "./components/landing/Sections.jsx";

export default function Landing({ onOpenDashboard }) {
  return (
    <div>
      <Hero onOpenDashboard={onOpenDashboard} />
      <Finding />
      <Pillars />
      <Honesty />
      <CallToAction onOpenDashboard={onOpenDashboard} />
      <footer className="border-t border-border py-10">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 text-sm text-muted-foreground">
          <p>
            NetLift — an independent submission to the Razorpay AI Buildathon. Not a Razorpay
            product.
          </p>
          <p>Seed 20260905 · every figure reproducible</p>
        </div>
      </footer>
    </div>
  );
}
