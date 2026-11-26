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

/** Extracts the access token from the /api/v1/auth/login response. */
export function accessTokenFrom(response: unknown): string | null {
  if (response && typeof response === "object") {
    const token = (response as Record<string, unknown>).access_token;
    if (typeof token === "string" && token.length > 0) return token;
  }
  return null;
}
