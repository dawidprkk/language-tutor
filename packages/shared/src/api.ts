import type { components } from "./api-types";

// Friendly aliases for generated API schemas.
export type ApiLanguage = components["schemas"]["LanguageOut"];
export type ApiProfile = components["schemas"]["ProfileOut"];
export type ApiProfileUpdate = components["schemas"]["ProfileIn"];
export type ApiEnrollment = components["schemas"]["EnrollmentOut"];
export type ApiEnrollmentUpdate = components["schemas"]["EnrollmentIn"];
export type ApiLesson = components["schemas"]["LessonOut"];
export type ApiGuess = components["schemas"]["GuessIn"];
export type ApiGuessResult = components["schemas"]["GuessOut"];
export type ApiComplete = components["schemas"]["CompleteIn"];
export type ApiCompleteResult = components["schemas"]["CompleteOut"];
export type ApiWord = components["schemas"]["WordOut"];
export type ApiToken = components["schemas"]["TokenOut"];
export type ApiTalk = components["schemas"]["TalkOut"];
export type ApiQuestion = components["schemas"]["QuestionOut"];
export type ApiStoryGuess = components["schemas"]["StoryGuessIn"];
export type ApiStoryComplete = components["schemas"]["StoryCompleteIn"];

export type ApiPlacementState = components["schemas"]["PlacementStateOut"];
export type ApiPlacementQuestion = components["schemas"]["PlacementQuestionOut"];
export type ApiPlacementAnswer = components["schemas"]["PlacementAnswerIn"];
export type ApiPlacementAnswerResult = components["schemas"]["PlacementAnswerOut"];

export interface ApiClientOptions {
  baseUrl: string;
  fetch?: typeof fetch;
  /** Returns a Supabase access token, or null when signed out. */
  getAccessToken?: () => Promise<string | null | undefined> | string | null | undefined;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, url: string) {
    super(`API request failed with status ${status}: ${url}`);
    this.name = "ApiError";
    this.status = status;
  }
}

export function createApiClient({ baseUrl, fetch: fetchImpl, getAccessToken }: ApiClientOptions) {
  const root = baseUrl.replace(/\/+$/, "");

  async function request<T>(method: "GET" | "PUT" | "POST", path: string, body?: unknown): Promise<T> {
    const url = `${root}${path}`;
    const doFetch = fetchImpl ?? fetch;
    const headers: Record<string, string> = { Accept: "application/json" };
    const token = await getAccessToken?.();
    if (token) headers.Authorization = `Bearer ${token}`;
    const init: RequestInit = { method, headers };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    const res = await doFetch(url, init);
    if (!res.ok) throw new ApiError(res.status, url);
    return (await res.json()) as T;
  }

  return {
    getLanguages: (): Promise<ApiLanguage[]> => request<ApiLanguage[]>("GET", "/languages"),
    getProfile: (): Promise<ApiProfile> => request<ApiProfile>("GET", "/me/profile"),
    updateProfile: (data: ApiProfileUpdate): Promise<ApiProfile> =>
      request<ApiProfile>("PUT", "/me/profile", data),
    getEnrollments: (): Promise<ApiEnrollment[]> =>
      request<ApiEnrollment[]>("GET", "/me/enrollments"),
    saveEnrollment: (targetLanguage: string, data: ApiEnrollmentUpdate): Promise<ApiEnrollment> =>
      request<ApiEnrollment>("PUT", `/me/enrollments/${encodeURIComponent(targetLanguage)}`, data),
    getSampleLesson: (language: string): Promise<ApiLesson> =>
      request<ApiLesson>("GET", `/lessons/sample?language=${encodeURIComponent(language)}`),
    submitGuess: (data: ApiGuess): Promise<ApiGuessResult> =>
      request<ApiGuessResult>("POST", "/lessons/sample/guesses", data),
    startTalk: (language: string): Promise<ApiTalk> =>
      request<ApiTalk>("POST", "/lessons/sample/talk", { language }),
    completeSampleLesson: (data: ApiComplete): Promise<ApiCompleteResult> =>
      request<ApiCompleteResult>("POST", "/lessons/sample/complete", data),
    createStory: (language: string): Promise<ApiLesson> =>
      request<ApiLesson>("POST", "/lessons", { language }),
    getStory: (storyId: string): Promise<ApiLesson> =>
      request<ApiLesson>("GET", `/lessons/${encodeURIComponent(storyId)}`),
    submitStoryGuess: (storyId: string, data: ApiStoryGuess): Promise<ApiGuessResult> =>
      request<ApiGuessResult>("POST", `/lessons/${encodeURIComponent(storyId)}/guesses`, data),
    completeStory: (storyId: string, data: ApiStoryComplete): Promise<ApiCompleteResult> =>
      request<ApiCompleteResult>("POST", `/lessons/${encodeURIComponent(storyId)}/complete`, data),
    startPlacement: (language: string): Promise<ApiPlacementState> =>
      request<ApiPlacementState>("POST", "/placement", { language }),
    answerPlacement: (
      testId: string,
      questionIndex: number,
      answer: ApiPlacementAnswer["answer"],
    ): Promise<ApiPlacementAnswerResult> =>
      request<ApiPlacementAnswerResult>("POST", `/placement/${encodeURIComponent(testId)}/answers`, {
        question_index: questionIndex,
        answer,
      } satisfies ApiPlacementAnswer),
    getPlacement: (testId: string): Promise<ApiPlacementState> =>
      request<ApiPlacementState>("GET", `/placement/${encodeURIComponent(testId)}`),
    getWords: (language: string, filter?: string): Promise<ApiWord[]> => {
      let query = `language=${encodeURIComponent(language)}`;
      if (filter !== undefined) query += `&filter=${encodeURIComponent(filter)}`;
      return request<ApiWord[]>("GET", `/me/words?${query}`);
    },
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
