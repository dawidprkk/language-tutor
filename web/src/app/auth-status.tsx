"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getSupabase } from "../lib/supabase";

export function AuthStatus() {
  const [email, setEmail] = useState<string | null>(null);
  // Without Supabase config there is nothing to wait for: show the login link.
  const configured = Boolean(
    process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
  );
  const [ready, setReady] = useState(!configured);

  useEffect(() => {
    if (!configured) return;
    const { data } = getSupabase().auth.onAuthStateChange((_event, session) => {
      setEmail(session?.user.email ?? null);
      setReady(true);
    });
    return () => data.subscription.unsubscribe();
  }, [configured]);

  if (!ready) return <p className="text-sm text-neutral-400">&nbsp;</p>;
  if (!email) {
    return (
      <Link href="/login" className="text-sm underline">
        Log in
      </Link>
    );
  }
  return (
    <p className="flex items-center gap-3 text-sm">
      <span>Logged in as {email}</span>
      <button type="button" onClick={() => getSupabase().auth.signOut()} className="underline">
        Log out
      </button>
    </p>
  );
}
