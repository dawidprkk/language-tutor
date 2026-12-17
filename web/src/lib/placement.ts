import type { ApiPlacementAnswerResult, ApiPlacementQuestion, ApiPlacementState } from "@tutor/shared";
import { isLimitReached } from "./limits";

export const PLACEMENT_LIMIT_MESSAGE = "You've reached today's limit of placement tests. Come back tomorrow.";
export const PLACEMENT_ERROR_MESSAGE = "Something went wrong with the test. Please try again.";

// What the page shows: the current question (with its text), or the result level.
export interface PlacementView {
  testId: string;
  question: ApiPlacementQuestion | null;
  resultLevel: string | null;
}

export function viewFromState(state: ApiPlacementState): PlacementView {
  return {
    testId: state.test_id,
    question: state.question ?? null,
    resultLevel: state.result_level ?? null,
  };
}

// The answer response has no test id, so we keep the one we have.
export function viewAfterAnswer(view: PlacementView, result: ApiPlacementAnswerResult): PlacementView {
  return {
    testId: view.testId,
    question: result.question ?? null,
    resultLevel: result.result_level ?? null,
  };
}

export function isPlacementDone(view: PlacementView): boolean {
  return view.resultLevel !== null;
}

// The test id lives in the URL so a reload continues the same test.
export function placementPath(language: string, testId?: string): string {
  const base = `/placement/${encodeURIComponent(language)}`;
  return testId ? `${base}?test=${encodeURIComponent(testId)}` : base;
}

export function placementErrorMessage(error: unknown): string {
  return isLimitReached(error) ? PLACEMENT_LIMIT_MESSAGE : PLACEMENT_ERROR_MESSAGE;
}

// An open answer needs some text. "I don't know" sends null instead.
export function openAnswerValue(text: string): string | null {
  const trimmed = text.trim();
  return trimmed === "" ? null : trimmed;
}

export function questionKindLabel(kind: string): string {
  return kind === "open" ? "Type a short answer" : "Choose one answer";
}
