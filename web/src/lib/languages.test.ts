import { describe, expect, it } from "vitest";
import { LANGUAGES, findLanguage } from "./languages";

describe("findLanguage", () => {
  it("finds a language by code, ignoring case", () => {
    expect(findLanguage("ES")?.name).toBe("Spanish");
  });

  it("returns undefined for an unknown code", () => {
    expect(findLanguage("xx")).toBeUndefined();
  });

  it("has unique codes", () => {
    const codes = LANGUAGES.map((l) => l.code);
    expect(new Set(codes).size).toBe(codes.length);
  });
});
