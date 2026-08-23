import { useEffect, useState } from "react";
import Bias from "./components/Bias.jsx";
import ErrorBoundary from "./components/ErrorBoundary.jsx";
import Calibration from "./components/Calibration.jsx";
import Gates from "./components/Gates.jsx";
import Ledger from "./components/Ledger.jsx";
import Queue from "./components/Queue.jsx";
import { fetchJSON } from "./api.js";

const TABS = [
  ["queue", "Live queue", Queue],
  ["ledger", "The ledger", Ledger],
  ["bias", "Why the metric fails", Bias],
  ["calibration", "Calibration", Calibration],
  ["gates", "Gates", Gates],
];

export default function App() {
  const [tab, setTab] = useState("queue");
  const [health, setHealth] = useState(null);
  useEffect(() => {
    fetchJSON("/api/health").then(setHealth).catch(() => {});
  }, []);

  const Active = TABS.find(([id]) => id === tab)[2];

  return (
    <div className="mx-auto min-h-screen max-w-6xl px-6 py-8">
      <header className="mb-8">
        <div className="flex flex-wrap items-baseline gap-4">
          <h1 className="text-2xl font-bold tracking-tight">NetLift</h1>
          <p className="text-sm text-muted">
            RTO decisions in rupees, with an honest measurement of their lift.
          </p>
        </div>
        {health && (
          <p className="mt-2 text-xs text-muted">
            seed {health.seed} · Razorpay{" "}
            {health.external_apis.razorpay_test_mode
              ? "test mode"
              : "recorded fixtures"}{" "}
            · address scorer{" "}
            {health.external_apis.anthropic ? "Claude" : "deterministic fallback"}
          </p>
        )}
      </header>

      <nav className="mb-6 flex flex-wrap gap-2">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`rounded border px-3 py-1.5 text-sm transition ${
              tab === id
                ? "border-accent/50 bg-accent/10 text-accent"
                : "border-edge text-muted hover:text-white"
            }`}
          >
            {label}
          </button>
        ))}
      </nav>

      <main>
        <ErrorBoundary key={tab}>
          <Active />
        </ErrorBoundary>
      </main>

      <footer className="mt-10 border-t border-edge pt-4 text-xs text-muted">
        Panels other than the live queue show results precomputed at a fixed
        seed, so they cannot drift between reloads. Each names the command that
        reproduces it from a clean clone, with no credentials.
      </footer>
    </div>
  );
}
