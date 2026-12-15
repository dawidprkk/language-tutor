import { describe, expect, it } from "vitest";
import { apiFilter, dueLabel, statusLabel, timelineLabel } from "./insights";

describe("insights helpers", () => {
  it("labels when a word is due", () => {
    expect(dueLabel(null)).toBe("Not scheduled");
    expect(dueLabel(0)).toBe("Due now");
    expect(dueLabel(-1)).toBe("Due now");
    expect(dueLabel(1)).toBe("In 1 session");
    expect(dueLabel(2)).toBe("In 2 sessions");
  });

  it("labels statuses", () => {
    expect(statusLabel("new")).toBe("New");
    expect(statusLabel("learning")).toBe("Learning");
    expect(statusLabel("known")).toBe("Known");
    expect(statusLabel("odd")).toBe("Odd");
  });

  it("maps filters to API values", () => {
    expect(apiFilter("all")).toBeUndefined();
    expect(apiFilter("due_soon")).toBe("due_soon");
  });

  it("describes the timeline", () => {
    expect(timelineLabel([])).toBe("—");
    expect(timelineLabel([1, 3])).toBe("#1 #3");
  });
});
