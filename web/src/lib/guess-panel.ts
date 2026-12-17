import type { ApiGuessResult } from "@tutor/shared";
import { GUESS_LIMIT_MESSAGE, isLimitReached } from "./limits";

// State of the right-hand panel: nothing picked, asking for a guess, waiting, result or error.
export type GuessPanel =
  | { status: "idle" }
  | { status: "asking"; index: number }
  | { status: "loading"; index: number }
  | { status: "done"; index: number; result: ApiGuessResult }
  | { status: "error"; index: number; limit?: true };

export const GUESS_ERROR_MESSAGE = "Could not check your guess. Please try again.";

export function guessErrorMessage(panel: GuessPanel): string {
  return panel.status === "error" && panel.limit ? GUESS_LIMIT_MESSAGE : GUESS_ERROR_MESSAGE;
}

// After a daily limit error there is nothing to retry.
export function canRetryGuess(panel: GuessPanel): boolean {
  return !(panel.status === "error" && panel.limit);
}

export const idlePanel: GuessPanel = { status: "idle" };

// Clicking a word always starts a fresh guess for that word.
export function selectWord(index: number): GuessPanel {
  return { status: "asking", index };
}

export function canSubmit(guess: string, panel: GuessPanel): boolean {
  return guess.trim().length > 0 && (panel.status === "asking" || (panel.status === "error" && !panel.limit));
}

export function startSubmit(panel: GuessPanel): GuessPanel {
  return panel.status === "idle" ? panel : { status: "loading", index: panel.index };
}

// Ignore a response that arrives after the student picked another word.
export function finishSubmit(panel: GuessPanel, index: number, result: ApiGuessResult): GuessPanel {
  return panel.status === "loading" && panel.index === index ? { status: "done", index, result } : panel;
}

export function failSubmit(panel: GuessPanel, index: number, error?: unknown): GuessPanel {
  if (panel.status !== "loading" || panel.index !== index) return panel;
  return isLimitReached(error) ? { status: "error", index, limit: true } : { status: "error", index };
}

// Clicking the marked word again unmarks it and returns the panel to idle.
export function toggleWord(panel: GuessPanel, index: number): GuessPanel {
  return markedIndex(panel) === index ? idlePanel : selectWord(index);
}

// The marked word is derived from the panel: none when idle.
export function markedIndex(panel: GuessPanel): number | null {
  return panel.status === "idle" ? null : panel.index;
}

// Remember each token index a guess was submitted for, once.
export function rememberSubmitted(submitted: readonly number[], index: number): number[] {
  return submitted.includes(index) ? [...submitted] : [...submitted, index];
}

export function verdictLabel(verdict: string): string {
  switch (verdict.toLowerCase()) {
    case "right":
      return "Right";
    case "close":
      return "Close";
    default:
      return "Not quite";
  }
}
