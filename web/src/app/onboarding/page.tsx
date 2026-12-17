"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import type { ApiLanguage } from "@tutor/shared";
import { getAuthedApi } from "../../lib/api-client";
import { DEFAULT_LEVEL } from "../../lib/levels";
import { validateChoice } from "../../lib/onboarding";
import { placementPath } from "../../lib/placement";
import { getSupabase } from "../../lib/supabase";
import { LevelPicker } from "../level-picker";

export default function OnboardingPage() {
  return (
    <Suspense fallback={null}>
      <OnboardingForm />
    </Suspense>
  );
}

function OnboardingForm() {
  const router = useRouter();
  // `?add=1`: an onboarded user adds another language and keeps their native one.
  const adding = useSearchParams().get("add") === "1";
  const [languages, setLanguages] = useState<ApiLanguage[]>([]);
  const [native, setNative] = useState("");
  const [nativeKnown, setNativeKnown] = useState(false);
  const [target, setTarget] = useState("");
  const [level, setLevel] = useState(DEFAULT_LEVEL);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await getSupabase().auth.getSession();
        if (!data.session) {
          router.replace("/login");
          return;
        }
        const api = getAuthedApi();
        setLanguages(await api.getLanguages());
        if (adding) {
          const profile = await api.getProfile();
          if (profile.native_language) {
            setNative(profile.native_language);
            setNativeKnown(true);
          }
        }
      } catch {
        setError("Could not load languages. Please try again later.");
      }
    })();
  }, [router, adding]);

  // Skip the native step only once the saved native language has loaded.
  const skipNative = adding && nativeKnown;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    return save("/");
  }

  // Saves the languages (with the picked level), then opens `next`.
  async function save(next: string) {
    const problem = validateChoice(native, target);
    if (problem) {
      setError(problem);
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const api = getAuthedApi();
      if (!skipNative) await api.updateProfile({ native_language: native });
      await api.saveEnrollment(target, { level });
      router.replace(next);
    } catch {
      setError("Could not save your choice. Please try again.");
      setBusy(false);
    }
  }

  const field = "field";
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-8">
      <h1 className="font-serif text-3xl font-semibold tracking-tight">
        {adding ? "Add a language" : "Welcome"}
      </h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        {!skipNative && (
          <>
            <label htmlFor="native" className="text-sm font-medium">
              I speak
            </label>
            <select
              id="native"
              value={native}
              onChange={(e) => setNative(e.target.value)}
              className={field}
            >
              <option value="">Choose…</option>
              {languages.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.name}
                </option>
              ))}
            </select>
          </>
        )}
        <label htmlFor="target" className="text-sm font-medium">
          I want to learn
        </label>
        <select
          id="target"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          className={field}
        >
          <option value="">Choose…</option>
          {languages
            .filter((l) => l.code !== native)
            .map((l) => (
              <option key={l.code} value={l.code}>
                {l.name}
              </option>
            ))}
        </select>
        <label htmlFor="level" className="text-sm font-medium">
          My level
        </label>
        <LevelPicker id="level" value={level} onChange={setLevel} />
        <button
          type="submit"
          disabled={busy}
          className="btn-primary"
        >
          {busy ? "Saving…" : "Continue"}
        </button>
        <button
          type="button"
          disabled={busy}
          className="btn-secondary"
          onClick={() => save(placementPath(target))}
        >
          Find my level with a short test
        </button>
        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}
      </form>
    </main>
  );
}
