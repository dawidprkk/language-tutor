import { describe, expect, it } from "vitest";
import { canStartStory, failStory, idleNewStory, startStory, storyPath } from "./new-story";

describe("new story state", () => {
  it("goes idle -> loading -> error and can retry", () => {
    const loading = startStory(idleNewStory);
    expect(loading).toEqual({ status: "loading" });
    expect(canStartStory(loading)).toBe(false);
    const failed = failStory(loading);
    expect(failed).toEqual({ status: "error" });
    expect(canStartStory(failed)).toBe(true);
    expect(startStory(failed)).toEqual({ status: "loading" });
  });

  it("does not restart while loading", () => {
    const loading = startStory(idleNewStory);
    expect(startStory(loading)).toBe(loading);
  });

  it("only fails while loading", () => {
    expect(failStory(idleNewStory)).toBe(idleNewStory);
  });

  it("builds the story path", () => {
    expect(storyPath("abc-123")).toBe("/story/abc-123");
    expect(storyPath("a/b")).toBe("/story/a%2Fb");
  });
});
