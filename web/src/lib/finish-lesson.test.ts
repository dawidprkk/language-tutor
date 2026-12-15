import { describe, expect, it } from "vitest";
import {
  canFinish,
  finishFailed,
  finishSaved,
  idleFinish,
  savedMessage,
  startFinish,
} from "./finish-lesson";

const result = { session_number: 3, words_seen: 34 };

describe("finish lesson state", () => {
  it("starts idle and can finish", () => {
    expect(idleFinish).toEqual({ status: "idle" });
    expect(canFinish(idleFinish)).toBe(true);
  });

  it("moves idle -> saving -> done", () => {
    const saving = startFinish(idleFinish);
    expect(saving).toEqual({ status: "saving" });
    expect(canFinish(saving)).toBe(false);
    expect(finishSaved(saving, result)).toEqual({ status: "done", result });
  });

  it("moves saving -> error and allows retry", () => {
    const failed = finishFailed(startFinish(idleFinish));
    expect(failed).toEqual({ status: "error" });
    expect(canFinish(failed)).toBe(true);
    expect(startFinish(failed)).toEqual({ status: "saving" });
  });

  it("does not restart while saving or after done", () => {
    const saving = startFinish(idleFinish);
    expect(startFinish(saving)).toBe(saving);
    const done = finishSaved(saving, result);
    expect(canFinish(done)).toBe(false);
    expect(startFinish(done)).toBe(done);
  });

  it("ignores results when not saving", () => {
    expect(finishSaved(idleFinish, result)).toBe(idleFinish);
    expect(finishFailed(idleFinish)).toBe(idleFinish);
  });

  it("formats the saved message", () => {
    expect(savedMessage(result)).toBe("Session 3 saved: 34 words");
    expect(savedMessage({ session_number: 1, words_seen: 1 })).toBe("Session 1 saved: 1 word");
  });
});
