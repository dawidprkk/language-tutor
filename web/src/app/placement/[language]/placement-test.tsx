"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import type { ApiLanguage } from "@tutor/shared";
import { getAuthedApi } from "../../../lib/api-client";
import { findLanguage } from "../../../lib/languages";
import { levelLabel } from "../../../lib/levels";
import {
  isPlacementDone,
  openAnswerValue,
  placementErrorMessage,
  placementPath,
  questionKindLabel,
  shouldReloadPlacement,
  viewAfterAnswer,
  viewFromState,
  type PlacementView,
} from "../../../lib/placement";
import { getSupabase } from "../../../lib/supabase";

export function PlacementTest() {
  const { language } = useParams<{ language: string }>();
  const router = useRouter();
  const testParam = useSearchParams().get("test");
  const [view, setView] = useState<PlacementView | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(Boolean(testParam));
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [languages, setLanguages] = useState<ApiLanguage[]>([]);

  // Send visitors who are not logged in to /login; load language names for the hint.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { data } = await getSupabase().auth.getSession();
        if (!data.session) {
          router.replace("/login");
          return;
        }
        const list = await getAuthedApi().getLanguages();
        if (!cancelled) setLanguages(list);
      } catch {
        // Without names the hint falls back to the generic text.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [router]);

  // A reload with `?test=` continues the same test. Starting a test sets the
  // param too, but then the view is already loaded and nothing is fetched.
  useEffect(() => {
    if (!testParam || view?.testId === testParam) return;
    let cancelled = false;
    (async () => {
      try {
        const state = await getAuthedApi().getPlacement(testParam);
        if (!cancelled) setView(viewFromState(state));
      } catch (e) {
        if (!cancelled) setError(placementErrorMessage(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [testParam, view?.testId]);

  async function start() {
    setBusy(true);
    setError(null);
    try {
      const state = await getAuthedApi().startPlacement(language);
      setView(viewFromState(state));
      setText("");
      router.replace(placementPath(language, state.test_id));
    } catch (e) {
      setError(placementErrorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function send(answer: number | string | null) {
    if (!view?.question || busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await getAuthedApi().answerPlacement(view.testId, view.question.index, answer);
      setView(viewAfterAnswer(view, result));
      setText("");
    } catch (e) {
      if (shouldReloadPlacement(e)) {
        try {
          setView(viewFromState(await getAuthedApi().getPlacement(view.testId)));
          setText("");
        } catch (reloadError) {
          setError(placementErrorMessage(reloadError));
        }
      } else {
        setError(placementErrorMessage(e));
      }
    } finally {
      setBusy(false);
    }
  }

  function onSubmitOpen(e: FormEvent) {
    e.preventDefault();
    const value = openAnswerValue(text);
    if (value !== null) void send(value);
  }

  const question = view?.question ?? null;
  return (
    <main className="mx-auto flex min-h-screen max-w-[var(--measure)] flex-col justify-center gap-6 p-8">
      <h1 className="font-serif text-3xl font-semibold tracking-tight">Find my level</h1>

      {loading && <p className="text-sm text-muted">Loading…</p>}

      {!loading && !view && (
        <div className="flex flex-col gap-3">
          <p className="text-muted">
            A short test: read a text, answer a question, and we find your level. Each test counts toward
            your daily limit.
          </p>
          <button type="button" className="btn-primary" disabled={busy} onClick={start}>
            {busy ? "Starting…" : "Start the test"}
          </button>
        </div>
      )}

      {view && isPlacementDone(view) && (
        <div className="flex flex-col gap-3" aria-live="polite">
          <p className="text-muted">Your level is</p>
          <p className="font-serif text-2xl font-semibold">{levelLabel(view.resultLevel ?? "")}</p>
          <Link href="/" className="link-quiet">
            Go to the home page
          </Link>
        </div>
      )}

      {question && (
        <section className="flex flex-col gap-4" aria-label="Question">
          <p className="story">{question.text}</p>
          <p className="font-serif text-lg">{question.question}</p>
          <p className="text-sm text-muted">{questionKindLabel(question.kind, findLanguage(languages, language)?.name)}</p>
          {question.kind === "open" ? (
            <form onSubmit={onSubmitOpen} className="flex flex-col gap-2">
              <label htmlFor="answer" className="sr-only">
                Your answer
              </label>
              <input
                id="answer"
                className="field"
                value={text}
                maxLength={200}
                disabled={busy}
                onChange={(e) => setText(e.target.value)}
              />
              <button type="submit" className="btn-primary" disabled={busy || openAnswerValue(text) === null}>
                Send answer
              </button>
            </form>
          ) : (
            <ul className="flex flex-col gap-2">
              {question.options.map((option, i) => (
                <li key={i}>
                  <button
                    type="button"
                    className="btn-secondary w-full text-left"
                    disabled={busy}
                    onClick={() => send(i)}
                  >
                    {option}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => send(null)}>
            I don&apos;t know
          </button>
        </section>
      )}

      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </main>
  );
}
