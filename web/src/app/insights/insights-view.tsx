"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { ApiEnrollment, ApiLanguage, ApiWord } from "@tutor/shared";
import { getAuthedApi } from "../../lib/api-client";
import {
  INSIGHTS_FILTERS,
  apiFilter,
  dueLabel,
  statusLabel,
  timelineLabel,
  type InsightsFilter,
} from "../../lib/insights";
import { languageName } from "../../lib/languages";
import { getSupabase } from "../../lib/supabase";

export function InsightsView() {
  const router = useRouter();
  const [enrollments, setEnrollments] = useState<ApiEnrollment[]>([]);
  const [languages, setLanguages] = useState<ApiLanguage[]>([]);
  const [language, setLanguage] = useState<string | null>(null);
  const [filter, setFilter] = useState<InsightsFilter>("all");
  const [words, setWords] = useState<ApiWord[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await getSupabase().auth.getSession();
        if (!data.session) {
          router.replace("/login");
          return;
        }
        const api = getAuthedApi();
        const [list, langs] = await Promise.all([api.getEnrollments(), api.getLanguages()]);
        setEnrollments(list);
        setLanguages(langs);
        setLanguage(list[0]?.target_language ?? null);
      } catch {
        setError("Could not load your languages. Please try again later.");
      }
    })();
  }, [router]);

  useEffect(() => {
    if (!language) return;
    let cancelled = false;
    (async () => {
      try {
        const result = await getAuthedApi().getWords(language, apiFilter(filter));
        if (cancelled) return;
        setWords(result);
        setError(null);
      } catch {
        if (!cancelled) setError("Could not load your words. Please try again later.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [language, filter]);

  function changeLanguage(next: string) {
    setWords(null);
    setLanguage(next);
  }

  function changeFilter(next: InsightsFilter) {
    setWords(null);
    setFilter(next);
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-6 p-8">
      <div className="flex items-center justify-between gap-4">
        <h1 className="font-serif text-4xl font-semibold tracking-tight">Insights</h1>
        <Link href="/" className="link-quiet text-sm">
          Home
        </Link>
      </div>

      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}

      {enrollments.length > 1 && (
        <label className="flex items-center gap-3 text-sm text-muted">
          Language
          <select
            className="field"
            value={language ?? ""}
            onChange={(e) => changeLanguage(e.target.value)}
          >
            {enrollments.map((e) => (
              <option key={e.target_language} value={e.target_language}>
                {languageName(languages, e.target_language)}
              </option>
            ))}
          </select>
        </label>
      )}

      {language && (
        <div role="group" aria-label="Filter words" className="flex flex-wrap gap-2">
          {INSIGHTS_FILTERS.map((f) => (
            <button
              key={f.value}
              type="button"
              aria-pressed={filter === f.value}
              onClick={() => changeFilter(f.value)}
              className={`text-sm ${filter === f.value ? "btn-primary" : "btn-secondary"}`}
            >
              {f.label}
            </button>
          ))}
        </div>
      )}

      {words === null && language && !error && (
        <p className="text-sm text-muted">Loading words…</p>
      )}

      {words !== null && words.length === 0 && (
        <div className="rounded-card border border-border p-6">
          <p className="text-muted">
            {filter === "all" ? "You have not met any words yet." : "No words match this filter."}
          </p>
          {filter === "all" && language && (
            <Link
              href={`/lesson/${encodeURIComponent(language)}`}
              className="btn-primary mt-4 inline-block text-sm"
            >
              Start a lesson
            </Link>
          )}
        </div>
      )}

      {words !== null && words.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-muted">
              <tr className="border-b border-border">
                <th scope="col" className="py-2 pr-4 font-medium">Word</th>
                <th scope="col" className="py-2 pr-4 font-medium">Exposures</th>
                <th scope="col" className="py-2 pr-4 font-medium">Status</th>
                <th scope="col" className="py-2 pr-4 font-medium">Due</th>
                <th scope="col" className="py-2 font-medium">Sessions</th>
              </tr>
            </thead>
            <tbody>
              {words.map((w) => (
                <tr key={w.lemma} className="border-b border-border">
                  <th scope="row" className="py-3 pr-4 font-serif text-lg font-normal">
                    {w.lemma}
                  </th>
                  <td className="py-3 pr-4">{w.exposure_count}</td>
                  <td className="py-3 pr-4">
                    <span className="pill">{statusLabel(w.status)}</span>
                  </td>
                  <td className="py-3 pr-4">{dueLabel(w.sessions_until_due)}</td>
                  <td className="py-3 text-muted">{timelineLabel(w.timeline)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
