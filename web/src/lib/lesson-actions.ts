import type { ApiClient, ApiCompleteResult, ApiGuessResult, ApiLesson } from "@tutor/shared";

// The API calls a lesson view makes. The sample lesson and a generated story differ only here.
export interface LessonActions {
  load: () => Promise<ApiLesson>;
  submitGuess: (tokenIndex: number, guess: string) => Promise<ApiGuessResult>;
  complete: (unknownTokenIndexes: number[]) => Promise<ApiCompleteResult>;
}

export function sampleLessonActions(api: ApiClient, language: string): LessonActions {
  return {
    load: () => api.getSampleLesson(language),
    submitGuess: (token_index, guess) => api.submitGuess({ language, token_index, guess }),
    complete: (unknown_token_indexes) => api.completeSampleLesson({ language, unknown_token_indexes }),
  };
}

export function storyLessonActions(api: ApiClient, storyId: string): LessonActions {
  return {
    load: () => api.getStory(storyId),
    submitGuess: (token_index, guess) => api.submitStoryGuess(storyId, { token_index, guess }),
    complete: (unknown_token_indexes) => api.completeStory(storyId, { unknown_token_indexes }),
  };
}
