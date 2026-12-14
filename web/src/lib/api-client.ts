import { createApiClient } from "@tutor/shared";
import { getApiBaseUrl } from "./api-url";
import { getSupabase } from "./supabase";

// Browser API client that sends the current user's access token.
export function getAuthedApi() {
  return createApiClient({
    baseUrl: getApiBaseUrl(),
    getAccessToken: async () => (await getSupabase().auth.getSession()).data.session?.access_token,
  });
}
