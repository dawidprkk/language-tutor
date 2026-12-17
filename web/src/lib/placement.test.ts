import { ApiError } from "@tutor/shared";
import { describe, expect, it } from "vitest";
import {
  PLACEMENT_ERROR_MESSAGE,
  PLACEMENT_LIMIT_MESSAGE,
  isPlacementDone,
  openAnswerValue,
  placementErrorMessage,
  placementPath,
  questionKindLabel,
  shouldReloadPlacement,
  viewAfterAnswer,
  viewFromState,
} from "./placement";

const question = { index: 0, kind: "choice", level: "A1", options: ["a", "b"], question: "Q?", text: "Hola" };

describe("placement view", () => {
  it("shapes a state with a question", () => {
    const view = viewFromState({ test_id: "t1", question });
    expect(view).toEqual({ testId: "t1", question, resultLevel: null });
    expect(isPlacementDone(view)).toBe(false);
  });

  it("shapes a finished state", () => {
    const view = viewFromState({ test_id: "t1", question: null, result_level: "B1" });
    expect(view.resultLevel).toBe("B1");
    expect(isPlacementDone(view)).toBe(true);
  });

  it("replaces the question after an answer and keeps the test id", () => {
    const start = viewFromState({ test_id: "t1", question });
    const next = { ...question, index: 1, text: "Nuevo texto" };
    expect(viewAfterAnswer(start, { correct: true, question: next }).question?.text).toBe("Nuevo texto");
    const done = viewAfterAnswer(start, { correct: false, result_level: "A2" });
    expect(done).toEqual({ testId: "t1", question: null, resultLevel: "A2" });
  });
});

describe("placementPath", () => {
  it("adds the test id only when given", () => {
    expect(placementPath("es")).toBe("/placement/es");
    expect(placementPath("es", "a b")).toBe("/placement/es?test=a%20b");
  });
});

describe("placementErrorMessage", () => {
  it("uses the limit message for 429", () => {
    expect(placementErrorMessage(new ApiError(429, "x"))).toBe(PLACEMENT_LIMIT_MESSAGE);
    expect(placementErrorMessage(new ApiError(500, "x"))).toBe(PLACEMENT_ERROR_MESSAGE);
    expect(placementErrorMessage(new Error("x"))).toBe(PLACEMENT_ERROR_MESSAGE);
  });
});

describe("openAnswerValue", () => {
  it("trims and turns blank into null", () => {
    expect(openAnswerValue("  hola ")).toBe("hola");
    expect(openAnswerValue("   ")).toBeNull();
  });
});

describe("questionKindLabel", () => {
  it("labels both kinds", () => {
    expect(questionKindLabel("open")).toBe("Type a short answer");
    expect(questionKindLabel("choice")).toBe("Choose one answer");
  });

  it("names the language for open questions", () => {
    expect(questionKindLabel("open", "German")).toBe("Type a short answer in German");
    expect(questionKindLabel("open", null)).toBe("Type a short answer");
    expect(questionKindLabel("choice", "German")).toBe("Choose one answer");
  });
});

describe("shouldReloadPlacement", () => {
  it("reloads only on 422", () => {
    expect(shouldReloadPlacement(new ApiError(422, "x"))).toBe(true);
    expect(shouldReloadPlacement(new ApiError(429, "x"))).toBe(false);
    expect(shouldReloadPlacement(new Error("x"))).toBe(false);
  });
});
