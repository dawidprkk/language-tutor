import { ApiError } from "@tutor/shared";
import { TALK_LIMIT_MESSAGE, isLimitReached } from "./limits";

// State of a voice talk with the tutor, as the lesson page shows it.
export type TalkState =
  | { status: "idle" }
  | { status: "connecting" }
  | { status: "live"; tutor: string | undefined; endsAt: number }
  | { status: "ended"; reason: "student" | "time" }
  | { status: "failed"; message: string; limit?: true };

export const MIC_MESSAGE = "The tutor needs your microphone. Allow it in the browser, then try again.";
export const NOT_SET_UP_MESSAGE = "Voice talks are not set up on this server.";
export const NO_TUTOR_MESSAGE = "The tutor did not answer. Please try again later.";
export const FAILED_MESSAGE = "The talk stopped because of a connection problem. Please try again.";

export function startErrorMessage(error: unknown): string {
  if (isLimitReached(error)) return TALK_LIMIT_MESSAGE;
  return error instanceof ApiError && error.status === 503 ? NOT_SET_UP_MESSAGE : FAILED_MESSAGE;
}

// The tutor ends the talk when the time is up. Any earlier end is a problem.
export function stateAfterTutorLeft(endsAt: number | null, now: number): TalkState {
  return endsAt !== null && now >= endsAt
    ? { status: "ended", reason: "time" }
    : { status: "failed", message: FAILED_MESSAGE };
}

// LiveKit publishes the tutor's state as the attribute "lk.agent.state".
export function tutorLabel(state: string | undefined): string {
  switch (state) {
    case "listening":
      return "Your turn. The tutor is listening.";
    case "thinking":
      return "The tutor is thinking…";
    case "speaking":
      return "The tutor is speaking.";
    default:
      return "The tutor is getting ready…";
  }
}

export function formatRemaining(ms: number): string {
  const seconds = Math.max(0, Math.ceil(ms / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
