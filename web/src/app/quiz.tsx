"use client";

import { useState } from "react";
import type { ApiQuestion } from "@tutor/shared";
import { emptyAnswers, isCorrect, isQuizDone, pickAnswer, quizResultMessage, scoreQuiz } from "../lib/quiz";

// Multiple-choice questions about the story. The result is shown, not saved.
export function Quiz({ questions }: { questions: ApiQuestion[] }) {
  const [answers, setAnswers] = useState(() => emptyAnswers(questions));
  if (questions.length === 0) return null;
  return (
    <section className="mt-10" aria-label="Quiz">
      <h2 className="font-serif text-2xl font-semibold tracking-tight">Quiz</h2>
      <ol className="mt-4 flex flex-col gap-6">
        {questions.map((q, qi) => {
          const picked = answers[qi];
          return (
            <li key={qi}>
              <p className="font-serif text-lg">{q.question}</p>
              <ul className="mt-2 flex flex-col gap-2">
                {q.options.map((option, oi) => (
                  <li key={oi}>
                    <button
                      type="button"
                      className="btn-secondary w-full text-left"
                      aria-pressed={picked === oi}
                      disabled={picked !== null}
                      onClick={() => setAnswers((a) => pickAnswer(a, qi, oi))}
                    >
                      {option}
                    </button>
                  </li>
                ))}
              </ul>
              <div aria-live="polite">
                {picked !== null &&
                  (isCorrect(q, picked) ? (
                    <p className="mt-2 text-sm">Right!</p>
                  ) : (
                    <p className="mt-2 text-sm text-danger">
                      Not quite. The answer is: {q.options[q.answer_index]}
                    </p>
                  ))}
              </div>
            </li>
          );
        })}
      </ol>
      {isQuizDone(answers) && (
        <p className="mt-6 font-semibold" aria-live="polite">
          {quizResultMessage(scoreQuiz(questions, answers), questions.length)}
        </p>
      )}
    </section>
  );
}
