"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import type { ApiEnrollment, ApiLanguage } from "@tutor/shared";
import { getAuthedApi } from "../lib/api-client";
import { findLanguage, languageName } from "../lib/languages";
import { levelPill } from "../lib/levels";
import { needsOnboarding } from "../lib/onboarding";
import { placementPath } from "../lib/placement";
import { getSupabase } from "../lib/supabase";
import { NewStoryButton } from "./new-story-button";

const configured = Boolean(
  process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
);

// For logged-in users: redirect to onboarding if needed, else show enrollments.
// Logged-out visitors see `children` (the public language list) instead.
export function EnrollmentGate({ children }: { children?: ReactNode }) {
  const router = useRouter();
  const [enrollments, setEnrollments] = useState<ApiEnrollment[]>([]);
  const [languages, setLanguages] = useState<ApiLanguage[]>([]);
  const [native, setNative] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [status, setStatus] = useState<"loading" | "anonymous" | "member">(
    configured ? "loading" : "anonymous",
  );

  useEffect(() => {
    if (!configured) return;
    let cancelled = false;
    (async () => {
      try {
        const { data } = await getSupabase().auth.getSession();
        if (!data.session) {
          if (!cancelled) setStatus("anonymous");
          return;
        }
        const api = getAuthedApi();
        const [profile, list, langs] = await Promise.all([
          api.getProfile(),
          api.getEnrollments(),
          api.getLanguages(),
        ]);
        if (cancelled) return;
        if (needsOnboarding(profile, list)) {
          router.replace("/onboarding");
          return;
        }
        setEnrollments(list);
        setLanguages(langs);
        setNative(profile.native_language);
        setStatus("member");
      } catch {
        if (!cancelled) setFailed(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [router]);

  if (failed) {
    return (
      <p role="alert" className="text-sm text-danger">
        Could not load your profile.
      </p>
    );
  }
  if (status === "loading") return null;
  if (status === "anonymous") return <>{children}</>;
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-sm font-medium uppercase tracking-wide text-muted">
        Your languages
      </h2>
      {native && (
        <p className="text-sm text-muted">
          Native language: {languageName(languages, native)}
        </p>
      )}
      <ul className="flex flex-col gap-2">
        {enrollments.map((e) => {
          const lang = findLanguage(languages, e.target_language);
          return (
            <li
              key={e.target_language}
              className="flex items-center justify-between gap-4 rounded-card border border-border p-5"
            >
              <div>
                <div className="font-serif text-2xl">
                  {lang ? lang.native_name : languageName(languages, e.target_language)}
                </div>
                <div className="mt-1 flex items-center gap-2 text-sm text-muted">
                  <span>{languageName(languages, e.target_language)}</span>
                  <span className="pill">{levelPill(e.level)}</span>
                </div>
              </div>
              <div className="flex flex-col items-end gap-2">
                <Link
                  href={`/lesson/${encodeURIComponent(e.target_language)}`}
                  className="btn-primary text-sm"
                >
                  Start lesson
                </Link>
                <NewStoryButton language={e.target_language} />
                <Link href={placementPath(e.target_language)} className="link-quiet text-sm">
                  Find my level
                </Link>
              </div>
            </li>
          );
        })}
      </ul>
      <div className="flex flex-wrap items-center gap-3">
        <Link href="/onboarding?add=1" className="btn-secondary text-sm">
          Add another language
        </Link>
        <Link href="/insights" className="btn-secondary text-sm">
          Insights
        </Link>
      </div>
    </section>
  );
}
