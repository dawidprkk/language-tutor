import type { ApiTalk } from "@tutor/shared";
import { Room, RoomEvent, Track, createLocalAudioTrack, type LocalAudioTrack } from "livekit-client";
import { isLimitReached } from "./limits";
import { MIC_MESSAGE, NO_TUTOR_MESSAGE, startErrorMessage, stateAfterTutorLeft, type TalkState } from "./talk";

const TUTOR_STATE = "lk.agent.state";
export const TUTOR_JOINS_WITHIN_MS = 15_000;

// One voice talk: microphone, LiveKit room and the tutor's sound. Use it once.
export class TalkSession {
  private readonly room = new Room();
  private mic: LocalAudioTrack | null = null;
  private sounds: HTMLMediaElement[] = [];
  private noTutor: ReturnType<typeof setTimeout> | undefined;
  private endsAt: number | null = null;
  private finished = false;

  constructor(
    private readonly requestTalk: () => Promise<ApiTalk>,
    private readonly onState: (state: TalkState) => void,
  ) {}

  async start(): Promise<void> {
    this.onState({ status: "connecting" });
    // Ask for the microphone first: without it, no room opens and nothing is paid for.
    try {
      this.mic = await createLocalAudioTrack();
    } catch {
      this.finish({ status: "failed", message: MIC_MESSAGE });
      return;
    }
    if (this.finished) {
      this.mic.stop();
      return;
    }
    try {
      const talk = await this.requestTalk();
      if (this.finished) return;
      this.listen(talk.limit_seconds * 1000);
      await this.room.connect(talk.url, talk.token);
      if (this.finished) {
        void this.room.disconnect();
        return;
      }
      await this.room.localParticipant.publishTrack(this.mic);
      this.update(talk.limit_seconds * 1000);
      if (this.endsAt === null && !this.finished) {
        this.noTutor = setTimeout(
          () => this.finish({ status: "failed", message: NO_TUTOR_MESSAGE }),
          TUTOR_JOINS_WITHIN_MS,
        );
      }
    } catch (error) {
      const message = startErrorMessage(error);
      this.finish(isLimitReached(error) ? { status: "failed", message, limit: true } : { status: "failed", message });
    }
  }

  // The student ends the talk, or leaves the page.
  end(): void {
    this.finish({ status: "ended", reason: "student" });
  }

  private listen(limitMs: number): void {
    const update = () => this.update(limitMs);
    const tutorLeft = () => this.finish(stateAfterTutorLeft(this.endsAt, Date.now()));
    this.room
      .on(RoomEvent.ParticipantConnected, update)
      .on(RoomEvent.ParticipantAttributesChanged, update)
      .on(RoomEvent.ParticipantDisconnected, tutorLeft)
      .on(RoomEvent.Disconnected, tutorLeft)
      .on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind !== Track.Kind.Audio) return;
        const sound = track.attach();
        document.body.append(sound);
        this.sounds.push(sound);
      });
  }

  private update(limitMs: number): void {
    const tutor = [...this.room.remoteParticipants.values()].find((p) => p.isAgent);
    if (!tutor || this.finished) return;
    clearTimeout(this.noTutor);
    this.endsAt ??= Date.now() + limitMs;
    this.onState({ status: "live", tutor: tutor.attributes[TUTOR_STATE], endsAt: this.endsAt });
  }

  private finish(state: TalkState): void {
    if (this.finished) return;
    this.finished = true;
    clearTimeout(this.noTutor);
    this.mic?.stop();
    this.sounds.forEach((sound) => sound.remove());
    void this.room.disconnect();
    this.onState(state);
  }
}
