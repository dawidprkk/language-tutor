"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { ApiLesson } from "@tutor/shared";
import { getAuthedApi } from "../../../lib/api-client";
import { toggleMark } from "../../../lib/marks";
import { getSupabase } from "../../../lib/supabase";

export function LessonView() {
  const router = useRouter();
  const { language } = useParams<{ language: string }>();
  const [lesson, setLesson] = useState<ApiLesson | null>(null);
  const [marks, setMarks] = useState<ReadonlySet<number>>(new Set());
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await getSupabase().auth.getSession();
        if (!data.session) {
          router.replace("/login");
          return;
        }
        setLesson(await getAuthedApi().getSampleLesson(language));
      } catch {
        setError("Could not load the lesson. Please try again later.");
      }
    })();
  }, [language, router]);

  return (
    <main className="mx-auto grid min-h-screen max-w-5xl gap-8 p-8 md:grid-cols-[2fr_1fr]">
      <section>
        <Link href="/" className="text-sm text-neutral-500 underline">
          Back
        </Link>
        {error && (
          <p role="alert" className="mt-4 text-sm text-red-600">
            {error}
          </p>
        )}
        {!lesson && !error && <p className="mt-4 text-sm text-neutral-400">Loading lesson…</p>}
        {lesson && (
          <>
            <h1 className="mt-4 text-3xl font-bold tracking-tight">{lesson.title}</h1>
            <p className="mt-2 text-sm text-neutral-500">Click a word you don&apos;t know.</p>
            <p className="mt-6 whitespace-pre-wrap text-xl leading-relaxed">
              {lesson.tokens.map((t, i) => (
                <span key={i}>
                  {t.is_word ? (
                    <button
                      type="button"
                      aria-pressed={marks.has(i)}
                      onClick={() => setMarks((m) => toggleMark(m, i))}
                      className={
                        marks.has(i)
                          ? "rounded bg-yellow-200 px-0.5 underline"
                          : "rounded px-0.5 hover:bg-neutral-100"
                      }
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
          </>
        )}
      </section>
      <aside className="rounded-xl border border-dashed border-neutral-300 p-4 text-sm text-neutral-400">
        Guess and explanation coming soon.
      </aside>
    </main>
  );
}
