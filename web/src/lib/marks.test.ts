import { describe, expect, it } from "vitest";
import { toggleMark } from "./marks";

describe("toggleMark", () => {
  it("adds an unmarked index", () => {
    expect([...toggleMark(new Set(), 3)]).toEqual([3]);
  });
  it("removes a marked index", () => {
    expect(toggleMark(new Set([1, 3]), 3).has(3)).toBe(false);
  });
  it("does not mutate the input", () => {
    const marks = new Set([1]);
    toggleMark(marks, 2);
    expect([...marks]).toEqual([1]);
  });
});
