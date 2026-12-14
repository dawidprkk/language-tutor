import { describe, expect, it } from "vitest";
import { buildRedirectUrl, isValidEmail } from "./auth";

describe("isValidEmail", () => {
  it("accepts normal addresses, ignoring surrounding spaces", () => {
    expect(isValidEmail("a@b.co")).toBe(true);
    expect(isValidEmail("  a@b.co ")).toBe(true);
  });
  it("rejects bad addresses", () => {
    for (const v of ["", "abc", "a@b", "a b@c.de", "@b.co"]) {
      expect(isValidEmail(v)).toBe(false);
    }
  });
});

describe("buildRedirectUrl", () => {
  it("returns the app root", () => {
    expect(buildRedirectUrl("http://localhost:3000")).toBe("http://localhost:3000/");
    expect(buildRedirectUrl("https://x.app/")).toBe("https://x.app/");
  });
});
