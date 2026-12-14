"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import type { ApiLanguage } from "@tutor/shared";
import { getAuthedApi } from "../../lib/api-client";
import { DEFAULT_LEVEL } from "../../lib/levels";
import { validateChoice } from "../../lib/onboarding";
import { getSupabase } from "../../lib/supabase";
import { LevelPicker } from "../level-picker";

export default function OnboardingPage() {
  const router = useRouter();
  const [languages, setLanguages] = useState<ApiLanguage[]>([]);
  const [native, setNative] = useState("");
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
        setLanguages(await getAuthedApi().getLanguages());
      } catch {
        setError("Could not load languages. Please try again later.");
      }
    })();
  }, [router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const problem = validateChoice(native, target);
    if (problem) {
      setError(problem);
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const api = getAuthedApi();
      await api.updateProfile({ native_language: native });
      await api.saveEnrollment(target, { level });
      router.replace("/");
    } catch {
      setError("Could not save your choice. Please try again.");
      setBusy(false);
    }
  }

  const field = "rounded border border-neutral-300 px-3 py-2";
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-8">
      <h1 className="text-3xl font-bold tracking-tight">Welcome</h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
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
          className="rounded bg-black px-3 py-2 text-white disabled:opacity-50"
        >
          {busy ? "Saving…" : "Continue"}
        </button>
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
      </form>
    </main>
  );
}
