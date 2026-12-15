// Small formatting helpers for the insights page. No filtering logic here:
// filters are passed to the API as-is.

export type InsightsFilter = "all" | "due_soon" | "struggling" | "almost_learned";

export const INSIGHTS_FILTERS: { value: InsightsFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "due_soon", label: "Due soon" },
  { value: "struggling", label: "Struggling" },
  { value: "almost_learned", label: "Almost learned" },
];

// The API takes no filter for "all".
export function apiFilter(filter: InsightsFilter): string | undefined {
  return filter === "all" ? undefined : filter;
}

export function dueLabel(sessionsUntilDue: number | null): string {
  if (sessionsUntilDue === null) return "Not scheduled";
  if (sessionsUntilDue <= 0) return "Due now";
  if (sessionsUntilDue === 1) return "In 1 session";
  return `In ${sessionsUntilDue} sessions`;
}

const STATUS_LABELS: Record<string, string> = {
  new: "New",
  learning: "Learning",
  known: "Known",
};

export function statusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status.charAt(0).toUpperCase() + status.slice(1);
}

export function timelineLabel(timeline: number[]): string {
  return timeline.length === 0 ? "—" : timeline.map((n) => `#${n}`).join(" ");
}
