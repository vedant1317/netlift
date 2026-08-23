export function Panel({ title, subtitle, children, className = "" }) {
  return (
    <section
      className={`rounded-lg border border-edge bg-panel p-5 ${className}`}
    >
      {title && (
        <header className="mb-4">
          <h2 className="text-sm font-semibold tracking-wide text-white uppercase">
            {title}
          </h2>
          {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, tone = "", sub }) {
  const tones = { good: "text-good", bad: "text-bad", warn: "text-warn" };
  return (
    <div>
      <div className="text-xs tracking-wide text-muted uppercase">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${tones[tone] || ""}`}>
        {value}
      </div>
      {sub && <div className="mt-1 text-xs text-muted">{sub}</div>}
    </div>
  );
}

export function Loading({ what }) {
  return <p className="text-sm text-muted">Loading {what}…</p>;
}

export function Failed({ error }) {
  const missing = /has not been built/.test(error?.message || "");
  return (
    <div className="rounded border border-bad/40 bg-bad/5 p-4 text-sm">
      <p className="font-medium text-bad">
        {missing ? "Artifact not built" : "Could not load"}
      </p>
      <p className="mt-1 text-muted">{error?.message}</p>
      {missing && (
        <p className="mt-2 text-muted">
          These numbers are precomputed at a fixed seed so they cannot drift
          between reloads. They are never recomputed on request — a second way
          to produce a number is a second thing to keep honest.
        </p>
      )}
    </div>
  );
}

export function Provenance({ envelope }) {
  if (!envelope) return null;
  return (
    <p className="mt-4 border-t border-edge pt-3 text-xs text-muted">
      Recorded at seed {envelope.seed} · reproduce with{" "}
      <code className="text-accent">{envelope.command}</code>
    </p>
  );
}
