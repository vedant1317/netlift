import { useEffect, useState } from "react";
import Landing from "./features/landing/Landing.jsx";
import Dashboard from "./features/dashboard/Dashboard.jsx";

/**
 * Hash routing, so the dashboard is linkable and the back button works.
 *
 * Deliberately NOT wrapped in AnimatePresence. `mode="wait"` holds the incoming route until the
 * outgoing one's exit animation completes -- and an exit animation that never gets a frame leaves
 * the app stuck on the old page with the URL already changed. Navigation must never depend on an
 * animation finishing. The fade below is a CSS keyframe on the new content only, so the worst case
 * is an un-animated but correct render.
 */
export default function App() {
  const [route, setRoute] = useState(() =>
    window.location.hash === "#/dashboard" ? "dashboard" : "landing",
  );

  useEffect(() => {
    const onHash = () =>
      setRoute(window.location.hash === "#/dashboard" ? "dashboard" : "landing");
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const go = (next) => {
    window.location.hash = next === "dashboard" ? "#/dashboard" : "#/";
    window.scrollTo({ top: 0, behavior: "instant" });
  };

  return (
    <div key={route} className="animate-[rise_.3s_ease-out]">
      {route === "dashboard" ? (
        <Dashboard onBack={() => go("landing")} />
      ) : (
        <Landing onOpenDashboard={() => go("dashboard")} />
      )}
    </div>
  );
}
