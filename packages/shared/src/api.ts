import type { components } from "./api-types";

// Friendly aliases for generated API schemas. `Language` already names the
// UI language type in ./languages, so the API shape is `ApiLanguage`.
export type ApiLanguage = components["schemas"]["LanguageOut"];

export interface ApiClientOptions {
  baseUrl: string;
  fetch?: typeof fetch;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, url: string) {
    super(`API request failed with status ${status}: ${url}`);
    this.name = "ApiError";
    this.status = status;
  }
}

export function createApiClient({ baseUrl, fetch: fetchImpl }: ApiClientOptions) {
  const root = baseUrl.replace(/\/+$/, "");

  async function get<T>(path: string): Promise<T> {
    const url = `${root}${path}`;
    const doFetch = fetchImpl ?? fetch;
    const res = await doFetch(url, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new ApiError(res.status, url);
    return (await res.json()) as T;
  }

  return {
    getLanguages: (): Promise<ApiLanguage[]> => get<ApiLanguage[]>("/languages"),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
