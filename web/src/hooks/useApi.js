import { useCallback, useEffect, useState } from "react";

/**
 * Fetch a JSON endpoint, exposing all four states and cancelling in-flight requests.
 *
 * Without the AbortController, switching tabs quickly can let a slow earlier request resolve last
 * and overwrite the newer screen's data -- the user sees the previous tab's numbers under the
 * current tab's heading, with nothing to indicate it.
 */
export function useApi(path) {
  const [state, setState] = useState({ status: "loading", data: null, error: null });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState({ status: "loading", data: null, error: null });

    fetch(path, { signal: controller.signal })
      .then(async (response) => {
        const body = await response.json().catch(() => ({}));
        if (!response.ok) {
          throw new Error(body.detail || `${response.status} ${response.statusText}`);
        }
        return body;
      })
      .then((data) => setState({ status: "success", data, error: null }))
      .catch((error) => {
        if (error.name === "AbortError") return; // expected on unmount, not a failure
        setState({ status: "error", data: null, error });
      });

    return () => controller.abort();
  }, [path, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { ...state, retry };
}

export const rupees = (n, { sign = false } = {}) => {
  const value = Math.round(Math.abs(n)).toLocaleString("en-IN");
  if (n < 0) return `−₹${value}`;
  return `${sign ? "+" : ""}₹${value}`;
};

export const pct = (n, digits = 1) => `${(n * 100).toFixed(digits)}%`;

/** Indian short scale. The sign goes before the currency symbol, never between. */
export const compactRupees = (n) => {
  const abs = Math.abs(n);
  const sign = n < 0 ? "−" : "";
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(1)}Cr`;
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(1)}L`;
  if (abs >= 1e3) return `${sign}₹${Math.round(abs / 1e3)}k`;
  return `${sign}₹${Math.round(abs)}`;
};
