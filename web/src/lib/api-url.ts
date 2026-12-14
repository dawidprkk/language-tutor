export const DEFAULT_API_URL = "http://localhost:8000";

// Base URL of the API. Empty or unset falls back to the local dev server.
export function getApiBaseUrl(env: string | undefined = process.env.NEXT_PUBLIC_API_URL): string {
  const value = env?.trim();
  return value ? value : DEFAULT_API_URL;
}
