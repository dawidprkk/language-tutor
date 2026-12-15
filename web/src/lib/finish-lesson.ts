import type { ApiCompleteResult } from "@tutor/shared";

// State of the "Finish lesson" button: not started, saving, saved or failed (can retry).
export type FinishState =
  | { status: "idle" }
  | { status: "saving" }
  | { status: "done"; result: ApiCompleteResult }
  | { status: "error" };

export const FINISH_ERROR_MESSAGE = "Could not save the lesson. Please try again.";

export const idleFinish: FinishState = { status: "idle" };

// Only idle and error states can start a save, so a double click sends one request.
export function canFinish(state: FinishState): boolean {
  return state.status === "idle" || state.status === "error";
}

export function startFinish(state: FinishState): FinishState {
  return canFinish(state) ? { status: "saving" } : state;
}

export function finishSaved(state: FinishState, result: ApiCompleteResult): FinishState {
  return state.status === "saving" ? { status: "done", result } : state;
}

export function finishFailed(state: FinishState): FinishState {
  return state.status === "saving" ? { status: "error" } : state;
}

export function savedMessage(result: ApiCompleteResult): string {
  const noun = result.words_seen === 1 ? "word" : "words";
  return `Session ${result.session_number} saved: ${result.words_seen} ${noun}`;
}
