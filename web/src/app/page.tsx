import { Suspense } from "react";
import { AuthStatus } from "./auth-status";
import { EnrollmentGate } from "./enrollment-gate";
import { LanguageList } from "./language-list";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center gap-10 p-8">
      <AuthStatus />
      <div>
        <h1 className="font-serif text-4xl font-semibold tracking-tight">Language Tutor</h1>
        <p className="mt-3 text-lg text-muted">
          Speak with an AI tutor. It corrects you, remembers your mistakes and
          brings weak words back at the right time.
        </p>
      </div>
      <EnrollmentGate>
        <section>
          <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-muted">
            Pick a language
          </h2>
          <Suspense fallback={<p className="text-sm text-muted">Loading languages…</p>}>
            <LanguageList />
          </Suspense>
        </section>
      </EnrollmentGate>
      <p className="text-sm text-muted">Voice sessions are coming soon.</p>
    </main>
  );
}
