import { cn } from "@/lib/utils";

/**
 * A single figure with its label and supporting detail.
 *
 * No box, no gradient, no icon chrome. On a dense dashboard the border of a stat card is pure
 * noise -- the whitespace and the type scale already group these.
 */
export default function Metric({ label, value, tone, detail, className }) {
  return (
    <div className={cn("min-w-0", className)}>
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd
        className={cn(
          "hero-figure display mt-1.5 text-[26px] leading-none",
          tone === "pass" && "text-pass",
          tone === "fail" && "text-fail",
        )}
      >
        {value}
      </dd>
      {detail && <p className="tnum mt-1.5 text-xs text-muted-foreground">{detail}</p>}
    </div>
  );
}
