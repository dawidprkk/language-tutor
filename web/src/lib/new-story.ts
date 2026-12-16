// State of the "New story" button: ready, writing the story, or failed (can retry).
export type NewStoryState = { status: "idle" } | { status: "loading" } | { status: "error" };

export const NEW_STORY_ERROR_MESSAGE = "Could not write a new story. Please try again.";

export const idleNewStory: NewStoryState = { status: "idle" };

// Only idle and error can start, so a double click creates one story.
export function canStartStory(state: NewStoryState): boolean {
  return state.status !== "loading";
}

export function startStory(state: NewStoryState): NewStoryState {
  return canStartStory(state) ? { status: "loading" } : state;
}

export function failStory(state: NewStoryState): NewStoryState {
  return state.status === "loading" ? { status: "error" } : state;
}

export function storyPath(storyId: string): string {
  return `/story/${encodeURIComponent(storyId)}`;
}
