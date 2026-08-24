import { useEffect, useState } from "react";
import { fetchJSON } from "../api.js";
import { Failed, Loading, Panel } from "./ui/Shell.jsx";
import Reveal from "./ui/Reveal.jsx";

export default function Gates() {
  const [env, setEnv] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchJSON("/api/gates").then(setEnv).catch(setError);
  }, []);

  if (error) return <Failed error={error} />;
  if (!env) return <Panel title="Gates"><Loading what="the gates" /></Panel>;
  const gates = env.data.gates;
  const failed = gates.filter((g) => !g.passed).length;

  return (
    <Panel
      title="Every claim was given a gate before it was built"
      subtitle={`${gates.length} gates, ${failed} failed, ${failed} honoured. Two pillars are reported as negative results because they did not clear a bar set before the code existed.`}
    >
      <ul className="space-y-3">
        {gates.map((g, i) => (
          <Reveal
            key={g.id}
            delay={i * 0.07}
            className={`rounded-xl border p-5 ${g.passed ? "border-rzp-line bg-white" : "border-bad/25 bg-bad-soft/50"}`}
          >
            <div className="flex flex-wrap items-baseline gap-3">
              <span className="font-mono text-xs text-rzp-mute">{g.id}</span>
              <span className="font-medium">{g.claim}</span>
              <span
                className={`pill ml-auto px-2.5 py-0.5 text-xs font-medium tracking-wide uppercase ${g.passed ? "bg-good-soft text-good" : "bg-bad text-white"}`}
              >
                {g.outcome}
              </span>
            </div>
            <p className="mt-2 text-sm text-rzp-slate">{g.detail}</p>
            <p className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-rzp-mute">
              <code className="rounded bg-rzp-wash px-1.5 py-0.5 font-mono text-rzp-blue">
                {g.command}
              </code>
              <span className="opacity-70">{g.reference}</span>
            </p>
          </Reveal>
        ))}
      </ul>
      <p className="mt-5 border-t border-rzp-line pt-4 text-sm text-rzp-slate">{env.data.note}</p>
    </Panel>
  );
}
