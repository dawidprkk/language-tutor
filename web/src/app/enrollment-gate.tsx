"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { ApiEnrollment } from "@tutor/shared";
import { getAuthedApi } from "../lib/api-client";
import { levelLabel } from "../lib/levels";
import { needsOnboarding } from "../lib/onboarding";
import { getSupabase } from "../lib/supabase";

// For logged-in users: redirect to onboarding if needed, else show enrollments.
export function EnrollmentGate() {
  const router = useRouter();
  const [enrollments, setEnrollments] = useState<ApiEnrollment[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!process.env.NEXT_PUBLIC_SUPABASE_URL || !process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY) {
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const { data } = await getSupabase().auth.getSession();
        if (!data.session) return;
        const api = getAuthedApi();
        const [profile, list] = await Promise.all([api.getProfile(), api.getEnrollments()]);
        if (cancelled) return;
        if (needsOnboarding(profile, list)) router.replace("/onboarding");
        else setEnrollments(list);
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
  if (enrollments.length === 0) return null;
  return (
    <section>
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-neutral-500">
        Your languages
      </h2>
      <ul className="flex flex-col gap-2">
        {enrollments.map((e) => (
          <li key={e.target_language} className="rounded-xl border border-neutral-200 p-4">
            <span className="font-medium">{e.target_language}</span>
            <span className="ml-2 text-sm text-neutral-500">{levelLabel(e.level)}</span>
            <Link
              href={`/lesson/${encodeURIComponent(e.target_language)}`}
              className="ml-4 text-sm font-medium underline"
            >
              Start lesson
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
