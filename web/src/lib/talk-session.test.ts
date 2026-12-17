import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@tutor/shared";
import { TALK_LIMIT_MESSAGE } from "./limits";
import { FAILED_MESSAGE, MIC_MESSAGE, NO_TUTOR_MESSAGE, type TalkState } from "./talk";
import { TUTOR_JOINS_WITHIN_MS, TalkSession } from "./talk-session";

const lk = vi.hoisted(() => ({
  rooms: [] as { emit: (event: string) => void; tutorJoins: (state?: string) => void; disconnect: () => void }[],
  mic: { stop: vi.fn() },
  getMic: vi.fn(),
}));

vi.mock("livekit-client", () => ({
  RoomEvent: {
    ParticipantConnected: "joined",
    ParticipantAttributesChanged: "attributes",
    ParticipantDisconnected: "left",
    Disconnected: "disconnected",
    TrackSubscribed: "track",
  },
  Track: { Kind: { Audio: "audio" } },
  createLocalAudioTrack: lk.getMic,
  Room: class {
    handlers = new Map<string, () => void>();
    remoteParticipants = new Map<string, unknown>();
    localParticipant = { publishTrack: vi.fn(async () => {}) };
    connect = vi.fn(async () => {});
    disconnect = vi.fn();
    constructor() {
      lk.rooms.push(this);
    }
    on(event: string, handler: () => void) {
      this.handlers.set(event, handler);
      return this;
    }
    emit(event: string) {
      this.handlers.get(event)?.();
    }
    tutorJoins(state?: string) {
      this.remoteParticipants.set("a", { isAgent: true, attributes: { "lk.agent.state": state } });
      this.emit("joined");
    }
  },
}));

const talk = { url: "wss://x.test", token: "t", limit_seconds: 300 };

function setup(requestTalk = vi.fn(async () => talk)) {
  const states: TalkState[] = [];
  const session = new TalkSession(requestTalk, (s) => states.push(s));
  return { session, states, requestTalk, room: lk.rooms.at(-1)!, last: () => states.at(-1) };
}

beforeEach(() => {
  vi.useFakeTimers({ now: 0 });
  lk.mic.stop.mockClear();
  lk.getMic.mockResolvedValue(lk.mic);
});
afterEach(() => vi.useRealTimers());

describe("TalkSession", () => {
  it("asks for no token when the microphone is refused", async () => {
    lk.getMic.mockRejectedValue(new Error("denied"));
    const { session, last, requestTalk } = setup();
    await session.start();
    expect(last()).toEqual({ status: "failed", message: MIC_MESSAGE });
    expect(requestTalk).not.toHaveBeenCalled();
  });

  it("marks the failure as a limit on a 429, so there is no retry", async () => {
    const { session, last } = setup(vi.fn(async () => Promise.reject(new ApiError(429, "x"))));
    await session.start();
    expect(last()).toEqual({ status: "failed", message: TALK_LIMIT_MESSAGE, limit: true });
  });

  it("does not mark other start errors as a limit", async () => {
    const { session, last } = setup(vi.fn(async () => Promise.reject(new ApiError(500, "x"))));
    await session.start();
    expect(last()).toEqual({ status: "failed", message: FAILED_MESSAGE });
  });

  it("goes live when the tutor joins, and keeps the same end time", async () => {
    const { session, room, last } = setup();
    await session.start();
    room.tutorJoins("speaking");
    expect(last()).toEqual({ status: "live", tutor: "speaking", endsAt: 300_000 });
    vi.advanceTimersByTime(60_000);
    room.tutorJoins("listening");
    expect(last()).toEqual({ status: "live", tutor: "listening", endsAt: 300_000 });
  });

  it("gives up when no tutor joins", async () => {
    const { session, room, last } = setup();
    await session.start();
    vi.advanceTimersByTime(TUTOR_JOINS_WITHIN_MS);
    expect(last()).toEqual({ status: "failed", message: NO_TUTOR_MESSAGE });
    expect(room.disconnect).toHaveBeenCalled();
  });

  it("ends normally when the tutor closes the room after the limit", async () => {
    const { session, room, last } = setup();
    await session.start();
    room.tutorJoins();
    vi.advanceTimersByTime(300_000);
    room.emit("disconnected");
    expect(last()).toEqual({ status: "ended", reason: "time" });
  });

  it("stops the microphone once when the student ends the talk", async () => {
    const { session, room, states, last } = setup();
    await session.start();
    room.tutorJoins();
    session.end();
    room.emit("disconnected");
    expect(last()).toEqual({ status: "ended", reason: "student" });
    expect(states.filter((s) => s.status === "ended")).toHaveLength(1);
    expect(lk.mic.stop).toHaveBeenCalledOnce();
  });

  it("opens no room when the student leaves during the microphone question", async () => {
    const { session, requestTalk } = setup();
    const started = session.start();
    session.end();
    await started;
    expect(requestTalk).not.toHaveBeenCalled();
    expect(lk.mic.stop).toHaveBeenCalledOnce();
  });
});
