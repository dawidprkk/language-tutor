import type { ApiQuestion } from "@tutor/shared";

// The option picked for each question, or null while it is unanswered.
export type QuizAnswers = (number | null)[];

export function emptyAnswers(questions: readonly ApiQuestion[]): QuizAnswers {
  return questions.map(() => null);
}

// The first pick counts: an answered question cannot be changed.
export function pickAnswer(answers: QuizAnswers, question: number, option: number): QuizAnswers {
  if (question < 0 || question >= answers.length || answers[question] !== null) return answers;
  return answers.map((a, i) => (i === question ? option : a));
}

export function isCorrect(question: ApiQuestion, picked: number): boolean {
  return picked === question.answer_index;
}

export function scoreQuiz(questions: readonly ApiQuestion[], answers: QuizAnswers): number {
  return questions.filter((q, i) => answers[i] != null && isCorrect(q, answers[i])).length;
}

export function isQuizDone(answers: QuizAnswers): boolean {
  return answers.length > 0 && answers.every((a) => a !== null);
}

export function quizResultMessage(score: number, total: number): string {
  return `You got ${score} of ${total} right`;
}
