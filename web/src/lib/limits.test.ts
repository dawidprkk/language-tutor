import { ApiError } from "@tutor/shared";
import { describe, expect, it } from "vitest";
import { isLimitReached } from "./limits";

describe("isLimitReached", () => {
  it("is true only for a 429 ApiError", () => {
    expect(isLimitReached(new ApiError(429, "x"))).toBe(true);
    expect(isLimitReached(new ApiError(500, "x"))).toBe(false);
    expect(isLimitReached(new Error("429"))).toBe(false);
    expect(isLimitReached(undefined)).toBe(false);
  });
});
