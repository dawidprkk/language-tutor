"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { getAuthedApi } from "../lib/api-client";
import {
  NEW_STORY_ERROR_MESSAGE,
  canStartStory,
  failStory,
  idleNewStory,
  startStory,
  storyPath,
  type NewStoryState,
} from "../lib/new-story";

// Writes a new story for the language, then opens it.
export function NewStoryButton({ language }: { language: string }) {
  const router = useRouter();
  const [state, setState] = useState<NewStoryState>(idleNewStory);

  async function create() {
    if (!canStartStory(state)) return;
    setState(startStory(state));
    try {
      const story = await getAuthedApi().createStory(language);
      router.push(storyPath(story.story_id));
    } catch {
      setState((s) => failStory(s));
    }
  }

  return (
    <div aria-live="polite">
      <button type="button" className="btn-secondary text-sm" onClick={create} disabled={!canStartStory(state)}>
        {state.status === "loading" ? "Writing your story…" : state.status === "error" ? "Try again" : "New story"}
      </button>
      {state.status === "error" && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {NEW_STORY_ERROR_MESSAGE}
        </p>
      )}
    </div>
  );
}
