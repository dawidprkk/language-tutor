export type Language = {
  code: string;
  name: string;
  nativeName: string;
};

// Languages the tutor can teach. Add a language here to offer it in the UI.
export const LANGUAGES: Language[] = [
  { code: "en", name: "English", nativeName: "English" },
  { code: "de", name: "German", nativeName: "Deutsch" },
  { code: "es", name: "Spanish", nativeName: "Español" },
  { code: "pt-BR", name: "Portuguese (Brazil)", nativeName: "Português (Brasil)" },
  { code: "pl", name: "Polish", nativeName: "Polski" },
];

export function findLanguage(code: string): Language | undefined {
  const wanted = code.toLowerCase();
  return LANGUAGES.find((l) => l.code.toLowerCase() === wanted);
}
