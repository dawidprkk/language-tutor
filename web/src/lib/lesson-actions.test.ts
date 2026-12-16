import { describe, expect, it, vi } from "vitest";
import type { ApiClient } from "@tutor/shared";
import { sampleLessonActions, storyLessonActions } from "./lesson-actions";

function fakeApi() {
  return {
    getSampleLesson: vi.fn().mockResolvedValue("sample"),
    submitGuess: vi.fn().mockResolvedValue("guess"),
    completeSampleLesson: vi.fn().mockResolvedValue("done"),
    getStory: vi.fn().mockResolvedValue("story"),
    submitStoryGuess: vi.fn().mockResolvedValue("story-guess"),
    completeStory: vi.fn().mockResolvedValue("story-done"),
  };
}

describe("sampleLessonActions", () => {
  it("calls the sample lesson endpoints", async () => {
    const api = fakeApi();
    const actions = sampleLessonActions(api as unknown as ApiClient, "es");
    expect(await actions.load()).toBe("sample");
    expect(api.getSampleLesson).toHaveBeenCalledWith("es");
    await actions.submitGuess(4, "dog");
    expect(api.submitGuess).toHaveBeenCalledWith({ language: "es", token_index: 4, guess: "dog" });
    await actions.complete([1, 2]);
    expect(api.completeSampleLesson).toHaveBeenCalledWith({ language: "es", unknown_token_indexes: [1, 2] });
  });
});

describe("storyLessonActions", () => {
  it("calls the story endpoints", async () => {
    const api = fakeApi();
    const actions = storyLessonActions(api as unknown as ApiClient, "abc");
    expect(await actions.load()).toBe("story");
    expect(api.getStory).toHaveBeenCalledWith("abc");
    await actions.submitGuess(4, "dog");
    expect(api.submitStoryGuess).toHaveBeenCalledWith("abc", { token_index: 4, guess: "dog" });
    await actions.complete([1, 2]);
    expect(api.completeStory).toHaveBeenCalledWith("abc", { unknown_token_indexes: [1, 2] });
  });
});
