import { useEffect, useState } from "react";
import Bias from "./components/Bias.jsx";
import Calibration from "./components/Calibration.jsx";
import ErrorBoundary from "./components/ErrorBoundary.jsx";
import Gates from "./components/Gates.jsx";
import Ledger from "./components/Ledger.jsx";
import Queue from "./components/Queue.jsx";
import { fetchJSON } from "./api.js";

const TABS = [
  ["queue", "Live queue", "Decisions being made now", Queue],
  ["ledger", "The ledger", "Four numbers, with intervals", Ledger],
  ["bias", "Why the metric fails", "The headline result", Bias],
  ["calibration", "Calibration", "Right where trained, wrong where it decides", Calibration],
  ["gates", "Gates", "Five set in advance. Two failed.", Gates],
];

export default function Dashboard({ onBack }) {
  const [tab, setTab] = useState("queue");
  const [health, setHealth] = useState(null);

  useEffect(() => {
    fetchJSON("/api/health").then(setHealth).catch(() => {});
  }, []);

  const active = TABS.find(([id]) => id === tab);
  const Active = active[3];

  return (
    <div className="min-h-screen bg-rzp-wash/50">
      <header className="sticky top-0 z-20 border-b border-rzp-line bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-6 py-3.5">
          <button
            onClick={onBack}
            className="flex items-center gap-2.5 transition-opacity hover:opacity-70"
          >
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-rzp-blue text-sm font-semibold text-white">
              N
            </span>
            <span className="display text-base">NetLift</span>
          </button>
          <span className="hidden text-sm text-rzp-mute sm:block">
            RTO decisions in rupees, with an honest measurement of their lift
          </span>
          {health && (
            <div className="ml-auto flex items-center gap-4 text-xs text-rzp-mute">
              <span className="hidden lg:inline">seed {health.seed}</span>
              <Badge on={health.external_apis.razorpay_test_mode} label="Razorpay test mode" off="fixtures" />
              <Badge on={health.external_apis.anthropic} label="Claude" off="fallback scorer" />
            </div>
          )}
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-6 py-6 lg:flex-row">
        <nav className="lg:w-60 lg:shrink-0">
          <ul className="flex gap-2 overflow-x-auto lg:sticky lg:top-24 lg:flex-col lg:overflow-visible">
            {TABS.map(([id, label, hint]) => (
              <li key={id} className="shrink-0 lg:shrink">
                <button
                  onClick={() => setTab(id)}
                  className={`relative w-full rounded-xl px-4 py-2.5 text-left text-sm transition-colors ${
                    tab === id ? "text-rzp-blue" : "text-rzp-slate hover:text-rzp-ink"
                  }`}
                >
                  <span
                    aria-hidden="true"
                    className={`absolute inset-0 rounded-xl border transition-all duration-300 ${
                      tab === id
                        ? "border-rzp-blue/20 bg-rzp-blue/[0.07]"
                        : "border-transparent bg-transparent"
                    }`}
                  />
                  <span className="relative font-medium">{label}</span>
                  <span className="relative mt-0.5 hidden text-xs font-normal text-rzp-mute lg:block">
                    {hint}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <main className="min-w-0 flex-1">
          {/* Keyed CSS fade rather than AnimatePresence: a tab must render even if no frame
              ever paints. See the note in App.jsx. */}
          <div key={tab} className="animate-[fadeIn_.3s_ease-out]">
            <ErrorBoundary key={tab}>
              <Active />
            </ErrorBoundary>
          </div>

          <p className="mt-8 text-xs leading-relaxed text-rzp-mute">
            Panels other than the live queue show results precomputed at a fixed seed, so they
            cannot drift between reloads. Each names the command that reproduces it from a clean
            clone, with no credentials.
          </p>
        </main>
      </div>
    </div>
  );
}

function Badge({ on, label, off }) {
  return (
    <span className="pill flex items-center gap-1.5 border border-rzp-line px-2.5 py-1">
      <span className={`h-1.5 w-1.5 rounded-full ${on ? "bg-good" : "bg-rzp-mute/50"}`} />
      {on ? label : off}
    </span>
  );
}
