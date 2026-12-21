// Bearer session for the Gadget portal. The access token lives in
// sessionStorage only (cleared when the tab closes) and is revoked server-side
// on sign-out via /session/logout.
const KEY = "gadget.session.accessToken";

function storage(): Storage | null {
  try {
    return typeof sessionStorage === "undefined" ? null : sessionStorage;
  } catch {
    return null;
  }
}

export function setSession(accessToken: string): void {
  storage()?.setItem(KEY, accessToken);
}

export function hasSession(): boolean {
  return Boolean(storage()?.getItem(KEY));
}

export function clearSession(): void {
  storage()?.removeItem(KEY);
}

export function sessionHeaders(): Record<string, string> {
  const token = storage()?.getItem(KEY);
  return token ? { authorization: `Bearer ${token}` } : {};
}

/**
 * Authorization headers for API calls: prefers a live Microsoft 365 (Entra)
 * access token when the operator signed in via Entra, otherwise falls back to
 * the KoreNet JWT held in session storage.
 */
export async function authHeaders(): Promise<Record<string, string>> {
  const { microsoftAccessToken } = await import("./auth");
  const entra = await microsoftAccessToken();
  if (entra) return { authorization: `Bearer ${entra}` };
  return sessionHeaders();
}

/** Extracts the access token from the /api/v1/auth/login response. */
export function accessTokenFrom(response: unknown): string | null {
  if (response && typeof response === "object") {
    const token = (response as Record<string, unknown>).access_token;
    if (typeof token === "string" && token.length > 0) return token;
  }
  return null;
}
