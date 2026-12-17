import { ApiError } from "@tutor/shared";
import { describe, expect, it } from "vitest";
import { STORY_LIMIT_MESSAGE } from "./limits";
import {
  NEW_STORY_ERROR_MESSAGE,
  canStartStory,
  failStory,
  idleNewStory,
  startStory,
  storyErrorMessage,
  storyPath,
} from "./new-story";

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

  it("shows the limit message on a 429 and does not allow a retry", () => {
    const failed = failStory(startStory(idleNewStory), new ApiError(429, "x"));
    expect(failed).toEqual({ status: "error", limit: true });
    expect(canStartStory(failed)).toBe(false);
    expect(storyErrorMessage(failed)).toBe(STORY_LIMIT_MESSAGE);
    const other = failStory(startStory(idleNewStory), new ApiError(500, "x"));
    expect(storyErrorMessage(other)).toBe(NEW_STORY_ERROR_MESSAGE);
    expect(canStartStory(other)).toBe(true);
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
