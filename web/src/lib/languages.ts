type LanguageLike = { code: string; name: string; native_name: string };

// Find a language by code in the list returned by GET /languages.
export function findLanguage<T extends LanguageLike>(
  languages: readonly T[],
  code: string | null | undefined,
): T | undefined {
  return languages.find((l) => l.code === code);
}

// Display name for a code. Falls back to the code when it is not in the list.
export function languageName(languages: readonly LanguageLike[], code: string): string {
  return findLanguage(languages, code)?.name ?? code;
}
