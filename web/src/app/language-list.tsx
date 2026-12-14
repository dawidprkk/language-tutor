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
      <p role="alert" className="text-sm text-red-600">
        Could not load languages. Please try again later.
      </p>
    );
  }
  return (
    <ul className="grid grid-cols-2 gap-3">
      {languages.map((l) => (
        <li key={l.code} className="rounded-xl border border-neutral-200 p-4">
          <div className="font-medium">{l.name}</div>
          <div className="text-sm text-neutral-500">{l.native_name}</div>
        </li>
      ))}
    </ul>
  );
}
