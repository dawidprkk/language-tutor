export type Language = {
  code: string;
  name: string;
  nativeName: string;
};

// Languages the tutor can teach. Add a language here to offer it in the UI.
export const LANGUAGES: Language[] = [
  { code: "es", name: "Spanish", nativeName: "Español" },
  { code: "de", name: "German", nativeName: "Deutsch" },
  { code: "fr", name: "French", nativeName: "Français" },
  { code: "it", name: "Italian", nativeName: "Italiano" },
];

export function findLanguage(code: string): Language | undefined {
  return LANGUAGES.find((l) => l.code === code.toLowerCase());
}
