import type { components } from "./api-types";

// Friendly aliases for generated API schemas. `Language` already names the
// UI language type in ./languages, so the API shape is `ApiLanguage`.
export type ApiLanguage = components["schemas"]["LanguageOut"];
