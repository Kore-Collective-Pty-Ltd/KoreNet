import Constants from 'expo-constants';
import * as AuthSession from 'expo-auth-session';
import * as WebBrowser from 'expo-web-browser';

/**
 * KoreNation mobile M365 / Entra sign-in — fail-open, mirroring the web SPA
 * (services/chat-gateway/web/src/auth.ts) and the desktop client.
 *
 * Native OAuth2 authorization-code + PKCE against the sovereign Entra tenant,
 * acquiring an access token for the KoreNet API resource (api://korenet-production).
 * The token is attached as a Bearer on outbound calls so the mobile client carries
 * the same M365 identity the browser/desktop clients do.
 *
 * FAIL-OPEN: if the M365 config is absent, or sign-in has not happened, or any
 * step fails, getAuthHeader() returns {} and the app continues unauthenticated —
 * exactly as it did before. Nothing forces a sign-in; the header is only added
 * once a user has interactively signed in. There is NO silent auto-prompt.
 */

// Completes the auth session if the app was opened by a redirect (no-op otherwise).
WebBrowser.maybeCompleteAuthSession();

interface M365Config {
  enabled: boolean;
  tenantId: string;
  clientId: string;
  apiScope: string;
  redirectUri: string;
}

let _token: { accessToken: string; expiresAt: number } | null = null;

function readConfig(): M365Config {
  const extra = (Constants.expoConfig?.extra ?? {}) as {
    entraTenantId?: string;
    entraClientId?: string;
    entraApiScope?: string;
  };
  const tenantId = extra.entraTenantId ?? '';
  const clientId = extra.entraClientId ?? '';
  const apiScope = extra.entraApiScope ?? '';
  const redirectUri = AuthSession.makeRedirectUri({ scheme: 'korenation', path: 'auth' });
  return {
    enabled: Boolean(tenantId && clientId && apiScope),
    tenantId,
    clientId,
    apiScope,
    redirectUri,
  };
}

function discovery(tenantId: string): AuthSession.DiscoveryDocument {
  const authority = `https://login.microsoftonline.com/${tenantId}`;
  return {
    authorizationEndpoint: `${authority}/oauth2/v2.0/authorize`,
    tokenEndpoint: `${authority}/oauth2/v2.0/token`,
  };
}

/** True when the app was built with a complete M365 config. */
export function isAuthEnabled(): boolean {
  return readConfig().enabled;
}

/** True when a non-expired access token is held. */
export function isSignedIn(): boolean {
  return Boolean(_token && Date.now() < _token.expiresAt);
}

/**
 * Interactive sign-in. Opens the system browser for the Entra login, then
 * exchanges the auth code (PKCE) for an access token. Returns true on success.
 * Fail-open: any failure returns false and leaves the app unauthenticated.
 */
export async function signIn(): Promise<boolean> {
  const cfg = readConfig();
  if (!cfg.enabled) return false;
  try {
    const disco = discovery(cfg.tenantId);
    const request = new AuthSession.AuthRequest({
      clientId: cfg.clientId,
      scopes: [cfg.apiScope, 'openid', 'profile', 'offline_access'],
      redirectUri: cfg.redirectUri,
      usePKCE: true,
      responseType: AuthSession.ResponseType.Code,
    });
    await request.makeAuthUrlAsync(disco);
    const result = await request.promptAsync(disco);
    if (result.type !== 'success' || !result.params.code) return false;
    const exchanged = await AuthSession.exchangeCodeAsync(
      {
        clientId: cfg.clientId,
        code: result.params.code,
        redirectUri: cfg.redirectUri,
        scopes: [cfg.apiScope, 'openid', 'profile', 'offline_access'],
        extraParams: { code_verifier: request.codeVerifier ?? '' },
      },
      disco,
    );
    if (!exchanged.accessToken) return false;
    const ttlMs = (exchanged.expiresIn ?? 3600) * 1000;
    // Refresh 60s early to avoid edge-of-expiry rejections.
    _token = { accessToken: exchanged.accessToken, expiresAt: Date.now() + Math.max(0, ttlMs - 60_000) };
    return true;
  } catch {
    return false;
  }
}

/** Drops the in-memory token (session-scoped; a relaunch clears it regardless). */
export function signOut(): void {
  _token = null;
}

/**
 * Authorization header for outbound API calls. Returns {} when auth is disabled,
 * not signed in, or the token has expired (fail-open).
 */
export async function getAuthHeader(): Promise<Record<string, string>> {
  if (!readConfig().enabled) return {};
  if (_token && Date.now() < _token.expiresAt) {
    return { Authorization: `Bearer ${_token.accessToken}` };
  }
  return {};
}
