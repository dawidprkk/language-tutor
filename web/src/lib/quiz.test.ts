import { describe, expect, it } from "vitest";
import type { ApiQuestion } from "@tutor/shared";
import { emptyAnswers, isCorrect, isQuizDone, pickAnswer, quizResultMessage, scoreQuiz } from "./quiz";

const questions: ApiQuestion[] = [
  { question: "Q1", options: ["a", "b", "c"], answer_index: 1 },
  { question: "Q2", options: ["a", "b", "c"], answer_index: 0 },
  { question: "Q3", options: ["a", "b", "c"], answer_index: 2 },
];

describe("quiz", () => {
  it("starts with no answers", () => {
    expect(emptyAnswers(questions)).toEqual([null, null, null]);
    expect(isQuizDone(emptyAnswers(questions))).toBe(false);
  });

  it("records a pick and keeps the first one", () => {
    const first = pickAnswer(emptyAnswers(questions), 0, 2);
    expect(first).toEqual([2, null, null]);
    expect(pickAnswer(first, 0, 1)).toBe(first);
  });

  it("ignores an unknown question", () => {
    const empty = emptyAnswers(questions);
    expect(pickAnswer(empty, 5, 0)).toBe(empty);
  });

  it("checks one answer", () => {
    expect(isCorrect(questions[0], 1)).toBe(true);
    expect(isCorrect(questions[0], 0)).toBe(false);
  });

  it("scores only answered, correct questions", () => {
    expect(scoreQuiz(questions, [1, null, 0])).toBe(1);
    expect(scoreQuiz(questions, [1, 0, 2])).toBe(3);
  });

  it("is done when every question is answered", () => {
    expect(isQuizDone([1, 0, 0])).toBe(true);
    expect(isQuizDone([1, null, 0])).toBe(false);
    expect(isQuizDone([])).toBe(false);
  });

  it("words the result", () => {
    expect(quizResultMessage(2, 3)).toBe("You got 2 of 3 right");
  });
});
