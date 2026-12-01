/** M365 sign-in via KoreNet.API's OAuth2 auth-code flow.
 *
 *  GET {apiBase}/api/Auth/login/m365?returnUrl=<dashboard>
 *    → Entra sign-in
 *    → GET /api/Auth/callback/m365 mints a KoreNet session JWT
 *    → redirect back to <dashboard>#m365_token=…&m365_email=…
 *
 *  The JWT is stored in localStorage (same convention as the VIP frontend).
 */

const TOKEN_KEY = "korenet_m365_token";
const EMAIL_KEY = "korenet_m365_email";

export interface M365Session {
  token: string;
  email: string;
}

export function m365LoginUrl(apiBase: string, returnUrl: string): string {
  return `${apiBase.replace(/\/+$/, "")}/api/Auth/login/m365?returnUrl=${encodeURIComponent(returnUrl)}`;
}

/** Call once on app mount: captures the callback fragment if present,
 *  persists the session, and strips the token from the URL. */
export function consumeM365Callback(): M365Session | null {
  const hash = window.location.hash.replace(/^#/, "");
  if (!hash) return loadM365Session();
  const params = new URLSearchParams(hash);
  const token = params.get("m365_token");
  const email = params.get("m365_email");
  if (!token) return loadM365Session();
  const session = { token, email: email ?? "" };
  localStorage.setItem(TOKEN_KEY, session.token);
  localStorage.setItem(EMAIL_KEY, session.email);
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
  return session;
}

export function loadM365Session(): M365Session | null {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return null;
  return { token, email: localStorage.getItem(EMAIL_KEY) ?? "" };
}

export function clearM365Session(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(EMAIL_KEY);
}
