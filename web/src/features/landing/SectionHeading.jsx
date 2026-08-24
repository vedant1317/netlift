/** One rhythm for every section heading, matching the dashboard's type scale. */
export default function SectionHeading({ eyebrow, title, children }) {
  return (
    <div className="max-w-2xl">
      {eyebrow && (
        <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
          {eyebrow}
        </p>
      )}
      <h2 className="mt-3 text-[28px] leading-[1.15] sm:text-[34px]">{title}</h2>
      {children && <div className="mt-4 space-y-3 text-[15px] leading-relaxed text-slate">{children}</div>}
    </div>
  );
}
