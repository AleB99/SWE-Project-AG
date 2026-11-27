// Formats an ISO date from the event service for display, e.g. "6 Nov 2026"
export function formatDate(iso) {
  return new Date(iso).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}
