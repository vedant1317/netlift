
export function Panel({ title, subtitle, children, className = "", action }) {
  return (
    <section
      className={`animate-[fadeIn_.4s_ease-out] rounded-2xl border border-rzp-line bg-white ${className}`}
    >
      {title && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-rzp-line px-6 py-5">
          <div>
            <h2 className="text-lg">{title}</h2>
            {subtitle && <p className="mt-1 max-w-2xl text-sm text-rzp-slate">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className="px-6 py-5">{children}</div>
    </section>
  );
}

export function Stat({ label, value, tone = "", sub }) {
  const tones = { good: "text-good", bad: "text-bad", warn: "text-warn" };
  return (
    <div>
      <div className="text-xs tracking-wide text-rzp-mute uppercase">{label}</div>
      <div className={`display mt-1.5 text-3xl ${tones[tone] || "text-rzp-ink"}`}>{value}</div>
      {sub && <div className="mt-1.5 text-xs text-rzp-mute">{sub}</div>}
    </div>
  );
}

export function Loading({ what }) {
  return (
    <div className="space-y-3" role="status" aria-live="polite">
      <p className="text-sm text-rzp-mute">Loading {what}…</p>
      {[0, 1, 2].map((i) => (
        <div
          key={i}
          className="h-4 animate-pulse rounded bg-rzp-wash"
          style={{ width: `${90 - i * 18}%`, animationDelay: `${i * 0.15}s` }}
        />
      ))}
    </div>
  );
}

export function Failed({ error }) {
  const missing = /has not been built/.test(error?.message || "");
  return (
    <div className="rounded-xl border border-bad/25 bg-bad-soft p-5 text-sm">
      <p className="font-medium text-bad">{missing ? "Artifact not built" : "Could not load"}</p>
      <p className="mt-1 text-rzp-slate">{error?.message}</p>
      {missing && (
        <>
          <p className="mt-3 text-rzp-slate">
            These numbers are precomputed at a fixed seed so they cannot drift between reloads.
            They are never recomputed on request — a second way to produce a number is a second
            thing to keep honest.
          </p>
          <code className="mt-3 inline-block rounded-lg bg-rzp-ink px-3 py-1.5 font-mono text-xs text-white">
            uv run netlift build-artifacts
          </code>
        </>
      )}
    </div>
  );
}

export function Provenance({ envelope }) {
  if (!envelope) return null;
  return (
    <p className="mt-5 border-t border-rzp-line pt-4 text-xs text-rzp-mute">
      Recorded at seed {envelope.seed} · reproduce with{" "}
      <code className="rounded bg-rzp-wash px-1.5 py-0.5 font-mono text-rzp-blue">
        {envelope.command}
      </code>
    </p>
  );
}

export function Table({ head, children }) {
  return (
    <div className="-mx-6 overflow-x-auto px-6">
      <table className="w-full min-w-[520px] text-sm">
        <thead className="text-xs tracking-wide text-rzp-mute uppercase">
          <tr className="border-b border-rzp-line">
            {head.map((h, i) => (
              <th key={h} className={`py-2.5 font-medium ${i === 0 ? "text-left" : "text-right"}`}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-rzp-line">{children}</tbody>
      </table>
    </div>
  );
}
