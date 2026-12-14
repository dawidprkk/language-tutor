import { describe, expect, it } from "vitest";
import { findLanguage, languageName } from "./languages";

const languages = [
  { code: "pt-BR", name: "Portuguese (Brazil)", native_name: "Português (Brasil)" },
  { code: "pl", name: "Polish", native_name: "Polski" },
];

describe("languages", () => {
  it("finds a language by code", () => {
    expect(findLanguage(languages, "pt-BR")?.native_name).toBe("Português (Brasil)");
  });
  it("returns undefined for unknown or empty codes", () => {
    expect(findLanguage(languages, "xx")).toBeUndefined();
    expect(findLanguage(languages, null)).toBeUndefined();
  });
  it("returns the name, or the code as fallback", () => {
    expect(languageName(languages, "pl")).toBe("Polish");
    expect(languageName(languages, "xx")).toBe("xx");
  });
});
