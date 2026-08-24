import { useEffect, useRef, useState } from "react";

/** Give the observer this long before showing the content regardless. */
const FAILSAFE_MS = 900;

/**
 * Scroll-triggered reveal that cannot leave content permanently invisible.
 *
 * Deliberately CSS transitions rather than a JS animation library. A JS reveal starts the element
 * at `opacity: 0` and drives it to 1 on requestAnimationFrame -- and any environment that throttles
 * rAF (a background tab, a hidden pane, a headless screenshot) never advances the animation. The
 * element stays at its initial value: the text is in the DOM, correct, and permanently unreadable,
 * with no error to notice.
 *
 * With a CSS transition the class flip sets the final computed style whether or not a single frame
 * is ever painted. The animation is then purely decorative, which is what a reveal should be.
 */
export default function Reveal({ children, delay = 0, className = "", style }) {
  const ref = useRef(null);
  const [shown, setShown] = useState(false);
  //: True when the observer never fired and the failsafe had to step in. In that case we skip the
  //: transition entirely -- an interpolated transition is itself frame-driven, so animating from
  //: the fallback would land us back at opacity 0 in exactly the environments the fallback exists
  //: for. If we had to fall back, just show it.
  const [immediate, setImmediate] = useState(false);

  useEffect(() => {
    const node = ref.current;
    const reveal = () => setShown(true);

    if (typeof IntersectionObserver === "undefined" || !node) {
      reveal();
      return;
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          reveal();
          observer.disconnect();
        }
      },
      { threshold: 0.15 },
    );
    observer.observe(node);

    // If the observer never fires -- throttled, hidden, or simply unsupported -- show anyway.
    const failsafe = setTimeout(() => {
      setImmediate(true);
      reveal();
    }, FAILSAFE_MS);
    return () => {
      observer.disconnect();
      clearTimeout(failsafe);
    };
  }, []);

  return (
    <div
      ref={ref}
      data-shown={shown ? "true" : "false"}
      style={{
        transitionDelay: `${delay}s`,
        ...(immediate ? { transition: "none" } : null),
        ...style,
      }}
      className={`translate-y-6 opacity-0 transition-[opacity,transform] duration-700 ease-[cubic-bezier(.16,1,.3,1)] data-[shown=true]:translate-y-0 data-[shown=true]:opacity-100 motion-reduce:translate-y-0 motion-reduce:opacity-100 motion-reduce:transition-none ${className}`}
    >
      {children}
    </div>
  );
}
