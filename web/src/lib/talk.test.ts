import { ApiError } from "@tutor/shared";
import { describe, expect, it } from "vitest";
import { TALK_LIMIT_MESSAGE } from "./limits";
import {
  FAILED_MESSAGE,
  NOT_SET_UP_MESSAGE,
  formatRemaining,
  startErrorMessage,
  stateAfterTutorLeft,
  tutorLabel,
} from "./talk";

describe("formatRemaining", () => {
  it("shows minutes and seconds and never goes below zero", () => {
    expect(formatRemaining(300_000)).toBe("5:00");
    expect(formatRemaining(61_200)).toBe("1:02");
    expect(formatRemaining(-5_000)).toBe("0:00");
  });
});

describe("stateAfterTutorLeft", () => {
  it("is a normal end when the time is up", () => {
    expect(stateAfterTutorLeft(1_000, 1_000)).toEqual({ status: "ended", reason: "time" });
  });
  it("is a failure before that, or when the talk never started", () => {
    expect(stateAfterTutorLeft(1_000, 999).status).toBe("failed");
    expect(stateAfterTutorLeft(null, 999).status).toBe("failed");
  });
});

describe("messages", () => {
  it("explains a server without voice keys", () => {
    expect(startErrorMessage(new ApiError(503, "x"))).toBe(NOT_SET_UP_MESSAGE);
    expect(startErrorMessage(new Error("offline"))).toBe(FAILED_MESSAGE);
  });
  it("says the daily limit is reached on a 429", () => {
    expect(startErrorMessage(new ApiError(429, "x"))).toBe(TALK_LIMIT_MESSAGE);
  });
  it("says whose turn it is", () => {
    expect(tutorLabel("listening")).toContain("Your turn");
    expect(tutorLabel(undefined)).toContain("getting ready");
  });
});
