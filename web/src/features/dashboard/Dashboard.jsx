import { useEffect, useState } from "react";
import { ArrowLeft, Circle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { useApi } from "@/hooks/useApi";
import { cn } from "@/lib/utils";
import BiasPanel from "./BiasPanel.jsx";
import CalibrationPanel from "./CalibrationPanel.jsx";
import GatesPanel from "./GatesPanel.jsx";
import LedgerPanel from "./LedgerPanel.jsx";
import QueuePanel from "./QueuePanel.jsx";

const TABS = [
  { id: "queue", label: "Live queue", hint: "Decisions being made now", Panel: QueuePanel },
  { id: "ledger", label: "The ledger", hint: "Four numbers, with intervals", Panel: LedgerPanel },
  { id: "bias", label: "Why the metric fails", hint: "The headline result", Panel: BiasPanel },
  { id: "calibration", label: "Calibration", hint: "Right where trained, wrong where it decides", Panel: CalibrationPanel },
  { id: "gates", label: "Gates", hint: "Five set in advance. Two failed.", Panel: GatesPanel },
];

export default function Dashboard({ onBack }) {
  const [active, setActive] = useState(TABS[0].id);
  const { data: health } = useApi("/api/health");
  const Panel = TABS.find((t) => t.id === active).Panel;

  // Roving arrow-key navigation, which a plain list of buttons does not give you.
  const onKeyDown = (event) => {
    const i = TABS.findIndex((t) => t.id === active);
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
      event.preventDefault();
      setActive(TABS[(i + 1) % TABS.length].id);
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
      event.preventDefault();
      setActive(TABS[(i - 1 + TABS.length) % TABS.length].id);
    }
  };

  useEffect(() => {
    document.title = `${TABS.find((t) => t.id === active).label} · NetLift`;
  }, [active]);

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 border-b border-border bg-background/85 backdrop-blur">
        <div className="flex h-14 items-center gap-4 px-4 sm:px-6">
          <Button variant="ghost" size="sm" onClick={onBack} className="-ml-2 gap-2 px-2">
            <ArrowLeft aria-hidden="true" />
            <span className="font-display text-[15px] font-medium">NetLift</span>
          </Button>
          <Separator orientation="vertical" className="hidden h-5 sm:block" />
          <p className="hidden text-sm text-muted-foreground sm:block">
            RTO decisions in rupees, with an honest measurement of their lift
          </p>
          {health && (
            <div className="ml-auto flex items-center gap-3 text-xs text-muted-foreground">
              <span className="tnum hidden lg:inline">seed {health.seed}</span>
              <Status on={health.external_apis.razorpay_test_mode} on_="Razorpay test mode" off="Razorpay fixtures" />
              <Status on={health.external_apis.anthropic} on_="Claude" off="Fallback scorer" />
            </div>
          )}
        </div>
      </header>

      <div className="flex">
        <nav
          aria-label="Dashboard sections"
          className="sticky top-14 hidden h-[calc(100vh-3.5rem)] w-64 shrink-0 border-r border-border px-3 py-5 lg:block"
        >
          <ul role="tablist" aria-orientation="vertical" onKeyDown={onKeyDown} className="space-y-0.5">
            {TABS.map((tab) => (
              <li key={tab.id}>
                <button
                  role="tab"
                  aria-selected={active === tab.id}
                  tabIndex={active === tab.id ? 0 : -1}
                  onClick={() => setActive(tab.id)}
                  className={cn(
                    "w-full rounded-md px-3 py-2 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
                    active === tab.id ? "bg-muted" : "hover:bg-muted/60",
                  )}
                >
                  <span
                    className={cn(
                      "block text-sm font-medium",
                      active === tab.id ? "text-foreground" : "text-muted-foreground",
                    )}
                  >
                    {tab.label}
                  </span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">{tab.hint}</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>

        {/* Horizontal tabs below lg, where a 64-wide rail would eat the content column */}
        <div className="min-w-0 flex-1">
          <div className="border-b border-border px-4 lg:hidden">
            <ul role="tablist" className="-mb-px flex gap-1 overflow-x-auto">
              {TABS.map((tab) => (
                <li key={tab.id}>
                  <button
                    role="tab"
                    aria-selected={active === tab.id}
                    onClick={() => setActive(tab.id)}
                    className={cn(
                      "border-b-2 px-3 py-3 text-sm whitespace-nowrap transition-colors",
                      active === tab.id
                        ? "border-primary text-foreground"
                        : "border-transparent text-muted-foreground",
                    )}
                  >
                    {tab.label}
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <main className="mx-auto max-w-4xl px-4 py-6 sm:px-6 sm:py-8">
            <div key={active} className="animate-[rise_.3s_ease-out]" role="tabpanel">
              <Panel />
            </div>
            <p className="mt-8 text-xs leading-relaxed text-muted-foreground">
              Panels other than the live queue show results precomputed at a fixed seed, so they
              cannot drift between reloads. Each names the command that reproduces it from a clean
              clone, with no credentials.
            </p>
          </main>
        </div>
      </div>
    </div>
  );
}

function Status({ on, on_, off }) {
  return (
    <span className="flex items-center gap-1.5">
      <Circle
        className={cn("size-1.5 fill-current", on ? "text-pass" : "text-muted-foreground/50")}
        aria-hidden="true"
      />
      {on ? on_ : off}
    </span>
  );
}
