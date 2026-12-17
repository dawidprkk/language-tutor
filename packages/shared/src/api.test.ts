import { describe, expect, it, vi } from "vitest";
import { ApiError, createApiClient } from "./api";

const languages = [{ code: "es", name: "Spanish", native_name: "Español" }];

function fakeFetch(status: number, body: unknown) {
  return vi.fn<typeof fetch>(async () => new Response(JSON.stringify(body), { status }));
}

function headersOf(f: ReturnType<typeof fakeFetch>): Record<string, string> {
  return (f.mock.calls[0][1]?.headers ?? {}) as Record<string, string>;
}

describe("createApiClient", () => {
  it("calls the right URL without double slashes and parses the result", async () => {
    const f = fakeFetch(200, languages);
    const client = createApiClient({ baseUrl: "http://api.test/", fetch: f });
    await expect(client.getLanguages()).resolves.toEqual(languages);
    expect(f.mock.calls[0][0]).toBe("http://api.test/languages");
  });

  it("throws an error with the status code on 500", async () => {
    const client = createApiClient({ baseUrl: "http://api.test", fetch: fakeFetch(500, {}) });
    const err = await client.getLanguages().catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(500);
    expect((err as ApiError).message).toContain("500");
  });

  it("sends no Authorization header without a token", async () => {
    const f = fakeFetch(200, languages);
    await createApiClient({ baseUrl: "http://api.test", fetch: f }).getLanguages();
    expect(headersOf(f).Authorization).toBeUndefined();
    const f2 = fakeFetch(200, languages);
    await createApiClient({
      baseUrl: "http://api.test",
      fetch: f2,
      getAccessToken: async () => null,
    }).getLanguages();
    expect(headersOf(f2).Authorization).toBeUndefined();
  });

  it("sends a bearer token when available", async () => {
    const f = fakeFetch(200, { native_language: "en" });
    const client = createApiClient({
      baseUrl: "http://api.test",
      fetch: f,
      getAccessToken: async () => "tok",
    });
    await expect(client.getProfile()).resolves.toEqual({ native_language: "en" });
    expect(f.mock.calls[0][0]).toBe("http://api.test/me/profile");
    expect(f.mock.calls[0][1]?.method).toBe("GET");
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("updateProfile PUTs a JSON body", async () => {
    const f = fakeFetch(200, { native_language: "pl" });
    const client = createApiClient({ baseUrl: "http://api.test", fetch: f });
    await client.updateProfile({ native_language: "pl" });
    expect(f.mock.calls[0][0]).toBe("http://api.test/me/profile");
    expect(f.mock.calls[0][1]?.method).toBe("PUT");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify({ native_language: "pl" }));
    expect(headersOf(f)["Content-Type"]).toBe("application/json");
  });

  it("getEnrollments and saveEnrollment use the right URL and method", async () => {
    const enrollment = { target_language: "es", level: "A1", level_source: "self" };
    const f = fakeFetch(200, [enrollment]);
    const client = createApiClient({ baseUrl: "http://api.test", fetch: f });
    await expect(client.getEnrollments()).resolves.toEqual([enrollment]);
    expect(f.mock.calls[0][0]).toBe("http://api.test/me/enrollments");
    expect(f.mock.calls[0][1]?.method).toBe("GET");

    const f2 = fakeFetch(200, enrollment);
    await createApiClient({ baseUrl: "http://api.test", fetch: f2 }).saveEnrollment("es", {
      level: "A1",
    });
    expect(f2.mock.calls[0][0]).toBe("http://api.test/me/enrollments/es");
    expect(f2.mock.calls[0][1]?.method).toBe("PUT");
    expect(f2.mock.calls[0][1]?.body).toBe(JSON.stringify({ level: "A1" }));
  });

  it("getSampleLesson GETs the sample with an encoded language", async () => {
    const lesson = { story_id: "s", language: "es", title: "T", level: "A1", tokens: [] };
    const f = fakeFetch(200, lesson);
    const client = createApiClient({ baseUrl: "http://api.test", fetch: f });
    await expect(client.getSampleLesson("es")).resolves.toEqual(lesson);
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons/sample?language=es");
    expect(f.mock.calls[0][1]?.method).toBe("GET");
  });

  it("submitGuess POSTs a JSON body with the bearer token", async () => {
    const result = {
      context: "c",
      explanation: "e",
      lemma: "l",
      translation: "t",
      verdict: "correct",
      word: "w",
    };
    const f = fakeFetch(200, result);
    const client = createApiClient({
      baseUrl: "http://api.test",
      fetch: f,
      getAccessToken: async () => "tok",
    });
    const guess = { language: "es", token_index: 2, guess: "cat" };
    await expect(client.submitGuess(guess)).resolves.toEqual(result);
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons/sample/guesses");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify(guess));
    expect(headersOf(f)["Content-Type"]).toBe("application/json");
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("submitGuess throws ApiError on a non-OK response", async () => {
    const client = createApiClient({ baseUrl: "http://api.test", fetch: fakeFetch(422, {}) });
    const err = await client
      .submitGuess({ language: "es", token_index: 0, guess: "x" })
      .catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(422);
  });

  it("completeSampleLesson POSTs the body with auth", async () => {
    const f = fakeFetch(200, { session_number: 1, words_seen: 2 });
    const client = createApiClient({
      baseUrl: "http://api.test",
      fetch: f,
      getAccessToken: async () => "tok",
    });
    const data = { language: "es", unknown_token_indexes: [1, 2] };
    await expect(client.completeSampleLesson(data)).resolves.toEqual({
      session_number: 1,
      words_seen: 2,
    });
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons/sample/complete");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify(data));
    expect(headersOf(f)["Content-Type"]).toBe("application/json");
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("getWords encodes query params and omits a missing filter", async () => {
    const f = fakeFetch(200, []);
    const client = createApiClient({
      baseUrl: "http://api.test",
      fetch: f,
      getAccessToken: async () => "tok",
    });
    await client.getWords("es");
    expect(f.mock.calls[0][0]).toBe("http://api.test/me/words?language=es");
    expect(f.mock.calls[0][1]?.method).toBe("GET");
    expect(headersOf(f).Authorization).toBe("Bearer tok");
    const f2 = fakeFetch(200, []);
    await createApiClient({ baseUrl: "http://api.test", fetch: f2 }).getWords("p t", "a&b");
    expect(f2.mock.calls[0][0]).toBe("http://api.test/me/words?language=p%20t&filter=a%26b");
  });

  it("surfaces 401 as ApiError with status 401", async () => {
    const client = createApiClient({ baseUrl: "http://api.test", fetch: fakeFetch(401, {}) });
    const err = await client.getProfile().catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(401);
  });

  const lesson = {
    story_id: "s1",
    language: "es",
    level: "A1",
    title: "T",
    tokens: [],
    questions: [{ question: "q", options: ["a", "b"], answer_index: 0 }],
  };

  function authClient(f: ReturnType<typeof fakeFetch>) {
    return createApiClient({ baseUrl: "http://api.test", fetch: f, getAccessToken: () => "tok" });
  }

  it("createStory POSTs the language with auth", async () => {
    const f = fakeFetch(200, lesson);
    await expect(authClient(f).createStory("es")).resolves.toEqual(lesson);
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify({ language: "es" }));
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("getStory GETs the story by id with auth", async () => {
    const f = fakeFetch(200, lesson);
    await expect(authClient(f).getStory("a/b")).resolves.toEqual(lesson);
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons/a%2Fb");
    expect(f.mock.calls[0][1]?.method).toBe("GET");
    expect(f.mock.calls[0][1]?.body).toBeUndefined();
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("submitStoryGuess POSTs the guess to the story with auth", async () => {
    const result = { context: "c", explanation: "e", lemma: "l", translation: "t", verdict: "correct", word: "w" };
    const f = fakeFetch(200, result);
    const data = { token_index: 3, guess: "cat" };
    await expect(authClient(f).submitStoryGuess("s1", data)).resolves.toEqual(result);
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons/s1/guesses");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify(data));
    expect(headersOf(f)["Content-Type"]).toBe("application/json");
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("completeStory POSTs the unknown tokens to the story with auth", async () => {
    const f = fakeFetch(200, { session_number: 2, words_seen: 5 });
    const data = { unknown_token_indexes: [1, 4] };
    await expect(authClient(f).completeStory("s1", data)).resolves.toEqual({
      session_number: 2,
      words_seen: 5,
    });
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons/s1/complete");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify(data));
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("story methods throw ApiError on a non-OK response", async () => {
    const client = createApiClient({ baseUrl: "http://api.test", fetch: fakeFetch(404, {}) });
    const calls = [
      client.createStory("es"),
      client.getStory("s1"),
      client.submitStoryGuess("s1", { token_index: 0, guess: "x" }),
      client.completeStory("s1", { unknown_token_indexes: [] }),
    ];
    for (const call of calls) {
      const err = await call.catch((e: unknown) => e);
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).status).toBe(404);
    }
  });

  const question = { index: 0, kind: "mcq", level: "A1", options: ["a", "b"], question: "q", text: "t" };

  it("startPlacement POSTs the language with auth", async () => {
    const state = { test_id: "p1", question, result_level: null };
    const f = fakeFetch(200, state);
    await expect(authClient(f).startPlacement("es")).resolves.toEqual(state);
    expect(f.mock.calls[0][0]).toBe("http://api.test/placement");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify({ language: "es" }));
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("answerPlacement POSTs the answer to the test with auth", async () => {
    const result = { correct: true, question, result_level: null };
    const f = fakeFetch(200, result);
    await expect(authClient(f).answerPlacement("a/b", 2, 1)).resolves.toEqual(result);
    expect(f.mock.calls[0][0]).toBe("http://api.test/placement/a%2Fb/answers");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify({ question_index: 2, answer: 1 }));
    expect(headersOf(f)["Content-Type"]).toBe("application/json");
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("getPlacement GETs the test by id with auth", async () => {
    const state = { test_id: "p1", question: null, result_level: "B1" };
    const f = fakeFetch(200, state);
    await expect(authClient(f).getPlacement("p1")).resolves.toEqual(state);
    expect(f.mock.calls[0][0]).toBe("http://api.test/placement/p1");
    expect(f.mock.calls[0][1]?.method).toBe("GET");
    expect(f.mock.calls[0][1]?.body).toBeUndefined();
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });

  it("placement methods throw ApiError on a non-OK response", async () => {
    const client = createApiClient({ baseUrl: "http://api.test", fetch: fakeFetch(404, {}) });
    const calls = [
      client.startPlacement("es"),
      client.answerPlacement("p1", 0, "x"),
      client.getPlacement("p1"),
    ];
    for (const call of calls) {
      const err = await call.catch((e: unknown) => e);
      expect(err).toBeInstanceOf(ApiError);
      expect((err as ApiError).status).toBe(404);
    }
  });

  it("startTalk POSTs the language and returns the room to join", async () => {
    const talk = { url: "wss://x.test", token: "t", limit_seconds: 300 };
    const f = fakeFetch(200, talk);
    const client = createApiClient({ baseUrl: "http://api.test", fetch: f, getAccessToken: () => "tok" });
    await expect(client.startTalk("pl")).resolves.toEqual(talk);
    expect(f.mock.calls[0][0]).toBe("http://api.test/lessons/sample/talk");
    expect(f.mock.calls[0][1]?.method).toBe("POST");
    expect(f.mock.calls[0][1]?.body).toBe(JSON.stringify({ language: "pl" }));
    expect(headersOf(f).Authorization).toBe("Bearer tok");
  });
});
