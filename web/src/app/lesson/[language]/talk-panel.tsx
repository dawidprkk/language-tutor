"use client";

import { useEffect, useRef, useState } from "react";
import { getAuthedApi } from "../../../lib/api-client";
import { formatRemaining, tutorLabel, type TalkState } from "../../../lib/talk";
import { TalkSession } from "../../../lib/talk-session";

export function TalkPanel({ language }: { language: string }) {
  const [talk, setTalk] = useState<TalkState>({ status: "idle" });
  const session = useRef<TalkSession | null>(null);

  // Leaving the page ends the talk.
  useEffect(() => () => session.current?.end(), []);

  function start() {
    session.current = new TalkSession(() => getAuthedApi().startTalk(language), setTalk);
    void session.current.start();
  }

  const running = talk.status === "connecting" || talk.status === "live";

  return (
    <section aria-labelledby="talk-title" className="mt-10 max-w-[65ch] border-t border-border pt-6 text-sm">
      <h2 id="talk-title" className="font-serif text-xl font-semibold">
        Talk about the story
      </h2>
      <div role="status" className="mt-2">
        {talk.status === "connecting" && <p>Connecting to the tutor…</p>}
        {talk.status === "live" && <p>{tutorLabel(talk.tutor)}</p>}
        {talk.status === "ended" && (
          <p>{talk.reason === "time" ? "Time is up. Well done!" : "You ended the talk."}</p>
        )}
        {talk.status === "failed" && <p className="text-danger">{talk.message}</p>}
      </div>
      {!running && (
        <p className="mt-2 text-muted">
          A voice talk with an AI tutor, up to 5 minutes. Your voice is sent to LiveKit and its AI
          providers to run the talk.
        </p>
      )}
      <div className="mt-4 flex items-center gap-4">
        {running ? (
          <button type="button" className="btn-secondary" onClick={() => session.current?.end()}>
            End talk
          </button>
        ) : talk.status === "failed" && talk.limit ? null : (
          <button type="button" className="btn-secondary" onClick={start}>
            {talk.status === "idle" ? "Start talking" : "Talk again"}
          </button>
        )}
        {talk.status === "live" && <TimeLeft endsAt={talk.endsAt} />}
      </div>
    </section>
  );
}

function TimeLeft({ endsAt }: { endsAt: number }) {
  const [left, setLeft] = useState(() => endsAt - Date.now());
  useEffect(() => {
    const timer = setInterval(() => setLeft(endsAt - Date.now()), 1000);
    return () => clearInterval(timer);
  }, [endsAt]);
  return <span className="text-muted tabular-nums">{formatRemaining(left)} left</span>;
}
