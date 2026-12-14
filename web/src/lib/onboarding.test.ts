import { describe, expect, it } from "vitest";
import { needsOnboarding, validateChoice } from "./onboarding";

describe("needsOnboarding", () => {
  const enrollment = { target_language: "es" };
  it("is true without a native language", () => {
    expect(needsOnboarding({ native_language: null }, [enrollment])).toBe(true);
  });
  it("is true without enrollments", () => {
    expect(needsOnboarding({ native_language: "en" }, [])).toBe(true);
  });
  it("is false when both exist", () => {
    expect(needsOnboarding({ native_language: "en" }, [enrollment])).toBe(false);
  });
});

describe("validateChoice", () => {
  it("requires both languages", () => {
    expect(validateChoice("", "es")).not.toBeNull();
    expect(validateChoice("en", "")).not.toBeNull();
  });
  it("rejects identical languages", () => {
    expect(validateChoice("en", "en")).not.toBeNull();
  });
  it("accepts different languages", () => {
    expect(validateChoice("en", "es")).toBeNull();
  });
});
