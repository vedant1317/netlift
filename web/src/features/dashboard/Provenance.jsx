import { cn } from "@/lib/utils";

/** Every recorded figure names the command that reproduces it. Nothing here is unattributable. */
export default function Provenance({ envelope, className }) {
  if (!envelope) return null;
  return (
    <p className={cn("border-t border-border pt-4 text-xs text-muted-foreground", className)}>
      Recorded at seed {envelope.seed} · reproduce with{" "}
      <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-foreground">
        {envelope.command}
      </code>
    </p>
  );
}
