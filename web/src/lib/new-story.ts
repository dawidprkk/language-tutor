// State of the "New story" button: ready, writing the story, or failed (can retry).
import { STORY_LIMIT_MESSAGE, isLimitReached } from "./limits";

// A story error with `limit` set means today's limit is used up: no retry.
export type NewStoryState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; limit?: true };

export const NEW_STORY_ERROR_MESSAGE = "Could not write a new story. Please try again.";

export const idleNewStory: NewStoryState = { status: "idle" };

// Only idle and plain error can start, so a double click creates one story.
export function canStartStory(state: NewStoryState): boolean {
  return state.status !== "loading" && !(state.status === "error" && state.limit);
}

export function startStory(state: NewStoryState): NewStoryState {
  return canStartStory(state) ? { status: "loading" } : state;
}

export function failStory(state: NewStoryState, error?: unknown): NewStoryState {
  if (state.status !== "loading") return state;
  return isLimitReached(error) ? { status: "error", limit: true } : { status: "error" };
}

export function storyErrorMessage(state: NewStoryState): string {
  return state.status === "error" && state.limit ? STORY_LIMIT_MESSAGE : NEW_STORY_ERROR_MESSAGE;
}

export function storyPath(storyId: string): string {
  return `/story/${encodeURIComponent(storyId)}`;
}
