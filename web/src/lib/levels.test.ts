import { describe, expect, it } from "vitest";
import { DEFAULT_LEVEL, LEVELS, levelLabel, levelPill } from "./levels";

describe("levels", () => {
  it("covers A0 to C1 and defaults to A0", () => {
    expect(LEVELS.map((l) => l.value)).toEqual(["A0", "A1", "A2", "B1", "B2", "C1"]);
    expect(DEFAULT_LEVEL).toBe("A0");
  });

  it("labels known levels and falls back to the code", () => {
    expect(levelLabel("B1")).toContain("Intermediate");
    expect(levelLabel("Z9")).toBe("Z9");
  });

  it("formats a compact pill label", () => {
    expect(levelPill("A1")).toBe("A1 · Beginner");
    expect(levelPill("Z9")).toBe("Z9");
  });
});
