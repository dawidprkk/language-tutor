import { ApiError } from "@tutor/shared";

// The API answers 429 when the student used up a daily limit. The API owns the numbers.
export const STORY_LIMIT_MESSAGE = "You've reached today's limit of new stories. Come back tomorrow.";
export const GUESS_LIMIT_MESSAGE = "You've reached today's limit of word guesses. Come back tomorrow.";
export const TALK_LIMIT_MESSAGE = "You've reached today's limit of talks. Come back tomorrow.";

export function isLimitReached(error: unknown): boolean {
  return error instanceof ApiError && error.status === 429;
}
