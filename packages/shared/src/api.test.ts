import { describe, expect, it, vi } from "vitest";
import { ApiError, createApiClient } from "./api";

const languages = [{ code: "es", name: "Spanish", native_name: "Español" }];

function fakeFetch(status: number, body: unknown) {
  return vi.fn<typeof fetch>(async () => new Response(JSON.stringify(body), { status }));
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
});
