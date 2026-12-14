import { connection } from "next/server";
import { createApiClient } from "@tutor/shared";
import { getApiBaseUrl } from "../lib/api-url";

export async function LanguageList() {
  // Render per request, never at build time, so the build needs no running API.
  await connection();
  let languages;
  try {
    languages = await createApiClient({ baseUrl: getApiBaseUrl() }).getLanguages();
  } catch {
    return (
      <p role="alert" className="text-sm text-danger">
        Could not load languages. Please try again later.
      </p>
    );
  }
  return (
    <ul className="grid grid-cols-2 gap-3">
      {languages.map((l) => (
        <li key={l.code} className="rounded-card border border-border p-5">
          <div className="font-serif text-2xl">{l.native_name}</div>
          <div className="text-sm text-muted">{l.name}</div>
        </li>
      ))}
    </ul>
  );
}
