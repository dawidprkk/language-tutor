"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import type { ApiLesson } from "@tutor/shared";
import {
  FINISH_ERROR_MESSAGE,
  canFinish,
  finishFailed,
  finishSaved,
  idleFinish,
  savedMessage,
  startFinish,
  type FinishState,
} from "../../../lib/finish-lesson";
import {
  canRetryGuess,
  canSubmit,
  failSubmit,
  finishSubmit,
  guessErrorMessage,
  idlePanel,
  markedIndex,
  rememberSubmitted,
  startSubmit,
  toggleWord,
  verdictLabel,
  type GuessPanel,
} from "../../../lib/guess-panel";
import type { LessonActions } from "../../../lib/lesson-actions";
import { getSupabase } from "../../../lib/supabase";
import { NewStoryButton } from "../../new-story-button";
import { Quiz } from "../../quiz";
import { TalkPanel } from "./talk-panel";

interface LessonViewProps {
  // Must be stable between renders (memoize it); a new object reloads the lesson.
  actions: LessonActions;
  // Set on the sample lesson: shows the talk panel and a "New story" button.
  sampleLanguage?: string;
}

export function LessonView({ actions, sampleLanguage }: LessonViewProps) {
  const router = useRouter();
  const [lesson, setLesson] = useState<ApiLesson | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<GuessPanel>(idlePanel);
  const [guess, setGuess] = useState("");
  // Token indexes a guess was submitted for; "Finish lesson" sends them all.
  const [submitted, setSubmitted] = useState<number[]>([]);
  const [finish, setFinish] = useState<FinishState>(idleFinish);
  const marked = markedIndex(panel);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await getSupabase().auth.getSession();
        if (!data.session) {
          router.replace("/login");
          return;
        }
        setLesson(await actions.load());
      } catch {
        setError("Could not load the lesson. Please try again later.");
      }
    })();
  }, [actions, router]);

  function pickWord(index: number) {
    setGuess("");
    setPanel((p) => toggleWord(p, index));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (panel.status === "idle" || !canSubmit(guess, panel)) return;
    const index = panel.index;
    setSubmitted((s) => rememberSubmitted(s, index));
    setPanel(startSubmit(panel));
    try {
      const result = await actions.submitGuess(index, guess.trim());
      setPanel((p) => finishSubmit(p, index, result));
    } catch (error) {
      setPanel((p) => failSubmit(p, index, error));
    }
  }

  async function finishLesson() {
    if (!canFinish(finish)) return;
    setFinish(startFinish(finish));
    try {
      const result = await actions.complete(submitted);
      setFinish((f) => finishSaved(f, result));
    } catch {
      setFinish((f) => finishFailed(f));
    }
  }

  return (
    <main className="mx-auto grid min-h-screen max-w-5xl gap-8 p-8 md:grid-cols-[2fr_1fr]">
      <section>
        <Link href="/" className="link-quiet text-sm">
          Back
        </Link>
        {error && (
          <p role="alert" className="mt-4 text-sm text-danger">
            {error}
          </p>
        )}
        {!lesson && !error && <p className="mt-4 text-sm text-muted">Loading lesson…</p>}
        {lesson && (
          <>
            <h1 className="mt-4 font-serif text-3xl font-semibold tracking-tight">{lesson.title}</h1>
            <p className="mt-2 text-sm text-muted">Click a word you don&apos;t know.</p>
            <p className="story mt-6 whitespace-pre-wrap">
              {lesson.tokens.map((t, i) => (
                <span key={i}>
                  {t.is_word ? (
                    <button
                      type="button"
                      aria-pressed={marked === i}
                      onClick={() => pickWord(i)}
                      className="word"
                    >
                      {t.text}
                    </button>
                  ) : (
                    t.text
                  )}
                  {t.whitespace}
                </span>
              ))}
            </p>
            <div className="mt-8" aria-live="polite">
              {finish.status === "done" ? (
                <p>
                  {savedMessage(finish.result)}.{" "}
                  <Link href="/insights" className="link-quiet">
                    See your insights
                  </Link>
                </p>
              ) : (
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={finishLesson}
                  disabled={!canFinish(finish)}
                >
                  {finish.status === "saving" ? "Saving…" : "Finish lesson"}
                </button>
              )}
              {finish.status === "error" && (
                <p role="alert" className="mt-2 text-sm text-danger">
                  {FINISH_ERROR_MESSAGE}
                </p>
              )}
            </div>
            <Quiz key={lesson.story_id} questions={lesson.questions} />
            {sampleLanguage && (
              <>
                <div className="mt-8">
                  <NewStoryButton language={sampleLanguage} />
                </div>
                <TalkPanel language={sampleLanguage} />
              </>
            )}
          </>
        )}
      </section>
      <aside className="rounded-card border border-border p-4 text-sm" aria-live="polite">
        {panel.status === "idle" && <p className="text-muted">Pick a word to guess what it means.</p>}
        {(panel.status === "asking" || panel.status === "loading" || panel.status === "error") && (
          <form onSubmit={submit} key={panel.index}>
            <label htmlFor="guess" className="font-serif text-lg font-semibold">
              What do you think it means?
            </label>
            <input
              id="guess"
              className="field mt-3 w-full"
              value={guess}
              onChange={(e) => setGuess(e.target.value)}
              disabled={panel.status === "loading"}
              autoComplete="off"
            />
            {panel.status === "error" && (
              <p role="alert" className="mt-2 text-danger">
                {guessErrorMessage(panel)}
              </p>
            )}
            {canRetryGuess(panel) && (
              <button type="submit" className="btn-primary mt-3" disabled={!canSubmit(guess, panel)}>
                {panel.status === "loading" ? "Checking…" : "Check"}
              </button>
            )}
          </form>
        )}
        {panel.status === "done" && (
          <div>
            <p className="font-serif text-lg font-semibold">{verdictLabel(panel.result.verdict)}</p>
            <p className="mt-3">
              <span className="font-semibold">{panel.result.word}</span>: {panel.result.translation}
            </p>
            <p className="mt-3 text-muted">{panel.result.context}</p>
            <p className="mt-3">{panel.result.explanation}</p>
          </div>
        )}
      </aside>
    </main>
  );
}
