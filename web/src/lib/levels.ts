// UI labels for CEFR levels. Validation of levels lives in the API and core.
export const LEVELS = [
  { value: "A0", label: "A0 – Total beginner" },
  { value: "A1", label: "A1 – Beginner" },
  { value: "A2", label: "A2 – Elementary" },
  { value: "B1", label: "B1 – Intermediate" },
  { value: "B2", label: "B2 – Upper intermediate" },
  { value: "C1", label: "C1 – Advanced" },
] as const;

export const DEFAULT_LEVEL = "A0";

// Compact form for pills: "A1 · Beginner".
export function levelPill(level: string): string {
  return levelLabel(level).replace(" – ", " · ");
}

export function levelLabel(level: string): string {
  return LEVELS.find((l) => l.value === level)?.label ?? level;
}
