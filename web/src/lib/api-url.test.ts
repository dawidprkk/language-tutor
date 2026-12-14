import { describe, expect, it } from "vitest";
import { DEFAULT_API_URL, getApiBaseUrl } from "./api-url";

describe("getApiBaseUrl", () => {
  it("uses the given URL", () => {
    expect(getApiBaseUrl("https://api.example.com")).toBe("https://api.example.com");
  });

  it("falls back to localhost when unset or empty", () => {
    expect(getApiBaseUrl(undefined)).toBe(DEFAULT_API_URL);
    expect(getApiBaseUrl("")).toBe(DEFAULT_API_URL);
    expect(getApiBaseUrl("  ")).toBe(DEFAULT_API_URL);
  });
});
