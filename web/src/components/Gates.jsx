import { useEffect, useState } from "react";
import { fetchJSON } from "../api.js";
import { Failed, Loading, Panel } from "./Shell.jsx";

export default function Gates() {
  const [env, setEnv] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/gates").then(setEnv).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!env) return <Loading what="the gates" />;
  const gates = env.data.gates;
  const failed = gates.filter((g) => !g.passed).length;

  return (
    <Panel
      title="Every claim was given a gate before it was built"
      subtitle={`${gates.length} gates, ${failed} failed, ${failed} honoured. Two pillars are reported as negative results because they did not clear a bar set before the code existed.`}
    >
      <ul className="space-y-4">
        {gates.map((g) => (
          <li
            key={g.id}
            className={`rounded border-l-2 py-1 pl-4 ${g.passed ? "border-good/50" : "border-bad/60"}`}
          >
            <div className="flex flex-wrap items-baseline gap-3">
              <span className="font-mono text-xs text-muted">{g.id}</span>
              <span className="font-medium">{g.claim}</span>
              <span
                className={`ml-auto text-xs font-semibold tracking-wide uppercase ${g.passed ? "text-good" : "text-bad"}`}
              >
                {g.outcome}
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-300">{g.detail}</p>
            <p className="mt-1 text-xs text-muted">
              <code className="text-accent">{g.command}</code> · {g.reference}
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-5 border-t border-edge pt-4 text-sm text-muted">
        {env.data.note}
      </p>
    </Panel>
  );
}
