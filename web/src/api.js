// Every panel handles loading, error, and "artifact not built" explicitly. A dashboard about
// honest measurement should not render a blank box when it does not know something.
export async function fetchJSON(path) {
  const response = await fetch(path);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.detail || `${response.status} ${response.statusText}`);
  }
  return body;
}

export const rupees = (n) =>
  (n < 0 ? "-" : "") + "₹" + Math.abs(Math.round(n)).toLocaleString("en-IN");

export const pct = (n, digits = 1) => `${(n * 100).toFixed(digits)}%`;
