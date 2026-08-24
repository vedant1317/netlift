import { AlertCircle, Inbox, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

/** Every fetch renders four states. These are the three that are not `success`. */

export function LoadingState({ rows = 3, label }) {
  return (
    <div className="space-y-3" role="status" aria-live="polite">
      <span className="sr-only">Loading {label}</span>
      {Array.from({ length: rows }, (_, i) => (
        <div
          key={i}
          className="h-4 animate-pulse rounded bg-muted"
          style={{ width: `${88 - i * 16}%`, animationDelay: `${i * 120}ms` }}
        />
      ))}
    </div>
  );
}

export function ErrorState({ error, retry }) {
  const notBuilt = /has not been built/.test(error?.message || "");
  return (
    <div className="rounded-lg border border-border bg-muted/40 p-5">
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 size-4 shrink-0 text-fail" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">{notBuilt ? "Artifact not built" : "Could not load"}</p>
          <p className="mt-1 text-sm text-muted-foreground">{error?.message}</p>
          {notBuilt && (
            <>
              <p className="mt-3 text-sm text-muted-foreground">
                These figures are precomputed at a fixed seed so they cannot drift between reloads.
                They are never recomputed on request — a second way to produce a number is a second
                thing to keep honest.
              </p>
              <code className="mt-3 inline-block rounded bg-ink px-2.5 py-1.5 font-mono text-xs text-white">
                uv run netlift build-artifacts
              </code>
            </>
          )}
          {retry && (
            <Button variant="outline" size="sm" className="mt-4" onClick={retry}>
              <RefreshCw aria-hidden="true" />
              Retry
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

export function EmptyState({ message }) {
  return (
    <div className="flex flex-col items-center gap-2 py-10 text-center">
      <Inbox className="size-5 text-muted-foreground" aria-hidden="true" />
      <p className="text-sm text-muted-foreground">{message}</p>
    </div>
  );
}
