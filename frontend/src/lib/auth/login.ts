import { API_BASE_URL } from "@/lib/config";

export const NETWORK_ERROR_MESSAGE = "Unable to reach the server. Check that the backend is running.";
export const BAD_CREDENTIALS_MESSAGE = "Incorrect username or password.";

/** Exchanges a username and password for an access token. */
export async function loginWithCredentials(username: string, password: string): Promise<string> {
  const body = new URLSearchParams({ username, password });
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/auth/token`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString(),
    });
  } catch {
    throw new Error(NETWORK_ERROR_MESSAGE);
  }

  if (response.status === 401 || response.status === 400 || response.status === 422) {
    throw new Error(BAD_CREDENTIALS_MESSAGE);
  }
  if (!response.ok) {
    throw new Error(`Sign in failed (HTTP ${response.status}).`);
  }

  const data = (await response.json()) as { access_token?: string };
  if (!data.access_token) {
    throw new Error("Sign in failed: the server returned no token.");
  }
  return data.access_token;
}
