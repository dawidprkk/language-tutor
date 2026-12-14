import { Suspense } from "react";
import { AuthStatus } from "./auth-status";
import { EnrollmentGate } from "./enrollment-gate";
import { LanguageList } from "./language-list";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center gap-8 p-8">
      <AuthStatus />
      <div>
        <h1 className="text-4xl font-bold tracking-tight">Language Tutor</h1>
        <p className="mt-3 text-lg text-neutral-600">
          Speak with an AI tutor. It corrects you, remembers your mistakes and
          brings weak words back at the right time.
        </p>
      </div>
      <EnrollmentGate>
        <section>
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-neutral-500">
            Pick a language
          </h2>
          <Suspense fallback={<p className="text-sm text-neutral-400">Loading languages…</p>}>
            <LanguageList />
          </Suspense>
        </section>
      </EnrollmentGate>
      <p className="text-sm text-neutral-400">Voice sessions are coming soon.</p>
    </main>
  );
}
