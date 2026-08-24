import Reveal from "./Reveal.jsx";

export function Button({ as = "button", variant = "primary", className = "", ...props }) {
  const Tag = as;
  const styles = {
    primary:
      "bg-rzp-blue text-white hover:bg-rzp-bright shadow-[0_1px_2px_rgba(19,38,68,.2)]",
    ghost: "border border-white/25 text-white hover:bg-white/10",
    light: "border border-rzp-line text-rzp-slate hover:border-rzp-blue hover:text-rzp-blue",
  }[variant];
  return (
    <Tag
      className={`pill inline-flex items-center gap-2 px-5 py-2.5 text-sm font-medium transition-all duration-200 ${styles} ${className}`}
      {...props}
    />
  );
}

export function Eyebrow({ children, tone = "light" }) {
  const styles =
    tone === "dark"
      ? "border-white/15 bg-white/5 text-white/70"
      : "border-rzp-line bg-rzp-wash text-rzp-mute";
  return (
    <span
      className={`pill inline-flex items-center gap-2 border px-3 py-1 text-xs font-medium tracking-wide ${styles}`}
    >
      {children}
    </span>
  );
}

export function Section({ children, className = "", id }) {
  return (
    <section id={id} className={`mx-auto w-full max-w-6xl px-6 ${className}`}>
      <Reveal>{children}</Reveal>
    </section>
  );
}

export function Card({ children, className = "" }) {
  return (
    <div
      className={`rounded-2xl border border-rzp-line bg-white p-6 transition-shadow duration-300 hover:shadow-[0_8px_30px_rgba(19,38,68,.08)] ${className}`}
    >
      {children}
    </div>
  );
}
