import { describe, expect, it } from "vitest";
import { LANGUAGES, findLanguage } from "./languages";

describe("findLanguage", () => {
  it("finds a language by code, ignoring case", () => {
    expect(findLanguage("ES")?.name).toBe("Spanish");
  });

  it("lists the five supported languages in order", () => {
    expect(LANGUAGES).toEqual([
      { code: "en", name: "English", nativeName: "English" },
      { code: "de", name: "German", nativeName: "Deutsch" },
      { code: "es", name: "Spanish", nativeName: "Español" },
      { code: "pt-BR", name: "Portuguese (Brazil)", nativeName: "Português (Brasil)" },
      { code: "pl", name: "Polish", nativeName: "Polski" },
    ]);
  });

  it("finds pt-BR ignoring case", () => {
    expect(findLanguage("pt-br")?.name).toBe("Portuguese (Brazil)");
    expect(findLanguage("PT-BR")?.name).toBe("Portuguese (Brazil)");
  });

  it("no longer supports French or Italian", () => {
    expect(findLanguage("fr")).toBeUndefined();
    expect(findLanguage("it")).toBeUndefined();
  });

  it("returns undefined for an unknown code", () => {
    expect(findLanguage("xx")).toBeUndefined();
  });

  it("has unique codes", () => {
    const codes = LANGUAGES.map((l) => l.code);
    expect(new Set(codes).size).toBe(codes.length);
  });
});
