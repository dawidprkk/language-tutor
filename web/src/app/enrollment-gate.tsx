"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import type { ApiEnrollment, ApiLanguage } from "@tutor/shared";
import { getAuthedApi } from "../lib/api-client";
import { findLanguage, languageName } from "../lib/languages";
import { levelLabel } from "../lib/levels";
import { needsOnboarding } from "../lib/onboarding";
import { getSupabase } from "../lib/supabase";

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
      <p role="alert" className="text-sm text-red-600">
        Could not load your profile.
      </p>
    );
  }
  if (status === "loading") return null;
  if (status === "anonymous") return <>{children}</>;
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-neutral-500">
        Your languages
      </h2>
      {native && (
        <p className="text-sm text-neutral-600">
          Native language: {languageName(languages, native)}
        </p>
      )}
      <ul className="flex flex-col gap-2">
        {enrollments.map((e) => {
          const lang = findLanguage(languages, e.target_language);
          return (
            <li key={e.target_language} className="rounded-xl border border-neutral-200 p-4">
              <span className="font-medium">{languageName(languages, e.target_language)}</span>
              {lang && <span className="ml-2 text-sm text-neutral-500">{lang.native_name}</span>}
              <span className="ml-2 text-sm text-neutral-500">{levelLabel(e.level)}</span>
              <Link
                href={`/lesson/${encodeURIComponent(e.target_language)}`}
                className="ml-4 text-sm font-medium underline"
              >
                Start lesson
              </Link>
            </li>
          );
        })}
      </ul>
      <Link href="/onboarding?add=1" className="text-sm font-medium underline">
        Add another language
      </Link>
    </section>
  );
}
