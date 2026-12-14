import { describe, expect, it } from "vitest";
import type { ApiGuessResult } from "@tutor/shared";
import {
  canSubmit,
  failSubmit,
  finishSubmit,
  idlePanel,
  selectWord,
  startSubmit,
  verdictLabel,
} from "./guess-panel";

const result: ApiGuessResult = {
  context: "c",
  explanation: "e",
  lemma: "l",
  translation: "t",
  verdict: "right",
  word: "w",
};

describe("guess panel", () => {
  it("selecting a word asks for a guess without a result", () => {
    expect(selectWord(2)).toEqual({ status: "asking", index: 2 });
  });
  it("selecting another word replaces a finished guess", () => {
    const done = finishSubmit({ status: "loading", index: 2 }, 2, result);
    expect(done.status).toBe("done");
    expect(selectWord(5)).toEqual({ status: "asking", index: 5 });
  });
  it("disables submit for empty or blank guesses", () => {
    const p = selectWord(1);
    expect(canSubmit("", p)).toBe(false);
    expect(canSubmit("   ", p)).toBe(false);
    expect(canSubmit("dog", p)).toBe(true);
  });
  it("disables submit while loading, when done or idle", () => {
    expect(canSubmit("dog", { status: "loading", index: 1 })).toBe(false);
    expect(canSubmit("dog", { status: "done", index: 1, result })).toBe(false);
    expect(canSubmit("dog", idlePanel)).toBe(false);
  });
  it("allows retry after an error", () => {
    expect(canSubmit("dog", { status: "error", index: 1 })).toBe(true);
  });
  it("moves loading to done or error", () => {
    const loading = startSubmit(selectWord(1));
    expect(loading).toEqual({ status: "loading", index: 1 });
    expect(finishSubmit(loading, 1, result)).toEqual({ status: "done", index: 1, result });
    expect(failSubmit(loading, 1)).toEqual({ status: "error", index: 1 });
  });
  it("ignores stale responses for another word", () => {
    const asking = selectWord(7);
    expect(finishSubmit(asking, 1, result)).toBe(asking);
    expect(failSubmit(asking, 1)).toBe(asking);
  });
  it("startSubmit leaves idle alone", () => {
    expect(startSubmit(idlePanel)).toBe(idlePanel);
  });
  it("labels verdicts", () => {
    expect(verdictLabel("right")).toBe("Right");
    expect(verdictLabel("close")).toBe("Close");
    expect(verdictLabel("wrong")).toBe("Not quite");
    expect(verdictLabel("???")).toBe("Not quite");
  });
});
