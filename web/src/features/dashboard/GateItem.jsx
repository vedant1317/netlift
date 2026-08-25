import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { Check, X } from "lucide-react";
import GateDifference, { comparisonsOf } from "./GateDifference.jsx";

/**
 * Typography only, no numbers touched: the harness writes ASCII into its prose and the dashboard
 * writes a rupee with the sign, everywhere, on both routes.
 *
 * The minus rule only fires on a hyphen that opens a number -- after a space, bracket, comma or
 * equals -- so a real hyphen survives: "never-cut", "t-test" and "2026-09-05" are all left alone.
 * Without it a gate reads "-1.221" in its prose and "−1.221" in the figures directly beneath it.
 */
const typeset = (s) =>
  typeof s === "string"
    ? s
        .replace(/\s--\s/g, " — ")
        .replace(/\bRs\s+(?=\d)/g, "₹")
        .replace(/(^|[\s[(=,])-(?=[\d.])/g, "$1−")
    : s;

/**
 * One pre-registered gate.
 *
 * A failed gate is not an error state and must not read as one. The badge names what happened to
 * the claim, a second badge names what was done about it, and the consequence is set in the
 * foreground rather than greyed out -- two of these five failed and were honoured, which is the
 * result this project is proudest of.
 */
export default function GateItem({ gate, index }) {
  const passed = gate.passed !== false;
  const comparisons = comparisonsOf(gate);
  const outcome = typeset(gate.outcome);
  // A bare "not falsified" only restates the badge beside it. Anything longer is qualifying the
  // verdict -- a thin margin, a tie, what was cut -- and that is the whole point of the screen, so
  // the test is equality and not a prefix.
  const showOutcome = outcome && outcome.trim().toLowerCase() !== "not falsified";

  return (
    <li className="animate-[rise_.35s_ease-out] py-5" style={{ animationDelay: `${index * 45}ms` }}>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1.5">
        <span className="font-mono text-xs text-muted-foreground">{gate.id}</span>
        <span className="text-sm font-medium">{gate.claim}</span>
        <span className="ml-auto flex shrink-0 items-center gap-1.5">
          <Badge variant={passed ? "pass" : "fail"}>
            {passed ? (
              <Check className="size-3" aria-hidden="true" />
            ) : (
              <X className="size-3" aria-hidden="true" />
            )}
            {passed ? "not falsified" : "falsified"}
          </Badge>
          {!passed && (
            <Badge variant="outline">
              <Check className="size-3" aria-hidden="true" />
              honoured
            </Badge>
          )}
        </span>
      </div>

      {showOutcome && (
        <p className={cn("mt-2 text-sm leading-relaxed", passed ? "text-muted-foreground" : "font-medium")}>
          {outcome}
        </p>
      )}
      {gate.detail && (
        <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{typeset(gate.detail)}</p>
      )}

      {comparisons.map((difference, i) => (
        <GateDifference key={difference.label ?? i} difference={difference} unit={gate.unit} />
      ))}

      <p className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-foreground">
          {gate.command}
        </code>
        <span className="min-w-0 break-all">{gate.reference}</span>
      </p>
    </li>
  );
}
