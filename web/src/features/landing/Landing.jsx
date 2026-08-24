import Hero from "./Hero.jsx";
import FeedbackLoop from "./FeedbackLoop.jsx";
import Finding from "./Finding.jsx";
import Pillars from "./Pillars.jsx";
import Method from "./Method.jsx";
import Close from "./Close.jsx";

export default function Landing({ onOpenDashboard }) {
  return (
    <div>
      <Hero onOpenDashboard={onOpenDashboard} />
      <Finding />
      <FeedbackLoop />
      <Pillars />
      <Method />
      <Close onOpenDashboard={onOpenDashboard} />
      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-8 text-sm text-muted-foreground">
          <p>
            NetLift — an independent submission to the Razorpay AI Buildathon. Not a Razorpay
            product.
          </p>
          <p className="tnum">Seed 20260905 · every figure reproducible</p>
        </div>
      </footer>
    </div>
  );
}
