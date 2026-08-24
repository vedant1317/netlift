import { useEffect, useRef, useState } from "react";

/** If the count-up cannot run, snap to the value rather than displaying it. */
const FAILSAFE_MS = 1400;

/**
 * Counts up to a value when scrolled into view.
 *
 * The failure mode of a naive count-up is worse than no animation: it renders `0` -- a number that
 * is simply wrong -- and keeps rendering it if the animation loop never advances. So the final
 * value is written after a failsafe regardless, and the animation is an enhancement on top.
 */
export default function Counter({ to, format = (v) => Math.round(v).toLocaleString("en-IN"), duration = 1400 }) {
  const ref = useRef(null);
  const [value, setValue] = useState(0);
  const done = useRef(false);

  useEffect(() => {
    const node = ref.current;
    const finish = () => {
      if (!done.current) {
        done.current = true;
        setValue(to);
      }
    };
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduced || typeof IntersectionObserver === "undefined" || !node) {
      finish();
      return;
    }

    let raf;
    const run = () => {
      const start = performance.now();
      const step = (now) => {
        const t = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - t, 3);
        setValue(to * eased);
        if (t < 1) raf = requestAnimationFrame(step);
        else done.current = true;
      };
      raf = requestAnimationFrame(step);
    };

    const observer = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) {
        run();
        observer.disconnect();
      }
    }, { threshold: 0.5 });
    observer.observe(node);

    const failsafe = setTimeout(finish, FAILSAFE_MS);
    return () => {
      observer.disconnect();
      clearTimeout(failsafe);
      cancelAnimationFrame(raf);
    };
  }, [to, duration]);

  return <span ref={ref}>{format(value)}</span>;
}
