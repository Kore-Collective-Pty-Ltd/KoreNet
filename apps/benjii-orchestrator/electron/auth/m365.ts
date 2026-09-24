import { BrowserWindow, app } from 'electron';
import fs from 'node:fs';
import path from 'node:path';
import { PublicClientApplication, CryptoProvider, Configuration } from '@azure/msal-node';

/**
 * M365 / Entra authentication gate shown UP FRONT, before the orchestrator UI.
 *
 * Uses the MSAL public-client authorization-code + PKCE flow rendered in an
 * Electron BrowserWindow (system-of-record sign-in), so the operator must
 * authenticate with their Microsoft 365 identity before Benjii Prime opens.
 *
 * Config (env, non-secret identifiers only — no client secret for a public client):
 *   BENJII_M365_CLIENT_ID    Entra app (public client) id           [required for live auth]
 *   BENJII_M365_TENANT_ID    tenant id or 'organizations'/'common'  [default: organizations]
 *   BENJII_M365_REDIRECT_URI loopback redirect                      [default: http://localhost]
 *   BENJII_M365_SCOPES       space-separated scopes                 [default: User.Read openid profile email]
 *   BENJII_M365_AUTH_DISABLED = 'true'  → dev bypass (no sign-in)
 */

export interface M365Identity {
  authenticated: boolean;
  name?: string;
  username?: string;
  tenantId?: string;
  homeAccountId?: string;
  bypass?: boolean;
  error?: string;
  /**
   * The Entra access token, held in the MAIN process ONLY so it can be exchanged
   * for the user's sovereign credentials (LICK key / fleet JWT / mTLS cert). It is
   * NEVER included in any payload sent to the renderer.
   */
  accessToken?: string;
}

const DEFAULT_REDIRECT = 'http://localhost';
const DEFAULT_SCOPES = ['User.Read', 'openid', 'profile', 'email'];

/**
 * Prepopulated KoreNet defaults so the operator sees the tenant + application
 * (client) id already filled in the M365 settings. Both are PUBLIC identifiers
 * (not secrets) and remain fully overridable via the UI or the env vars.
 *
 * DEFAULT_CLIENT_ID is the dedicated public-client desktop registration
 * "KoreNation Benjii Orchestrator (Desktop)" (single-tenant korenet.cloud) with
 * the http://localhost loopback redirect + public-client flows enabled, so both
 * the interactive PKCE browser sign-in and the username/password (ROPC) sign-in
 * work out of the box.
 */
const DEFAULT_CLIENT_ID = 'e7fa1d72-1ab8-4cee-91ba-1e8bbbe16cda';
const DEFAULT_TENANT_ID = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';

/**
 * Runtime M365 config the operator can set from the UI (Sign-in flow) when no
 * env var is provided. Persisted to userData so it survives restarts. The client
 * id, tenant id and username are non-secret; the PASSWORD is held in the MAIN
 * process memory ONLY — never persisted to disk, logged, or sent to the renderer.
 */
let runtimeClientId: string | undefined;
let runtimeTenantId: string | undefined;
let runtimeUsername: string | undefined;
let m365Password: string | undefined;

function m365ConfigPath(): string {
  try {
    return path.join(app.getPath('userData'), 'benjii-m365.json');
  } catch {
    return path.join(process.cwd(), 'benjii-m365.json');
  }
}

/** Load any persisted operator-entered M365 client id / tenant at startup. */
export function loadPersistedM365Config(): void {
  try {
    const p = m365ConfigPath();
    if (fs.existsSync(p)) {
      const j = JSON.parse(fs.readFileSync(p, 'utf8')) as { clientId?: string; tenantId?: string; username?: string };
      runtimeClientId = j.clientId || runtimeClientId;
      runtimeTenantId = j.tenantId || runtimeTenantId;
      runtimeUsername = j.username || runtimeUsername;
    }
  } catch {
    /* ignore malformed persisted config */
  }
}

/** Set (and persist) the M365 client id / tenant / username entered by the operator. */
export function setRuntimeM365Config(clientId?: string, tenantId?: string, username?: string): void {
  runtimeClientId = clientId?.trim() || undefined;
  runtimeTenantId = tenantId?.trim() || undefined;
  if (username !== undefined) runtimeUsername = username.trim() || undefined;
  try {
    fs.writeFileSync(
      m365ConfigPath(),
      JSON.stringify({ clientId: runtimeClientId, tenantId: runtimeTenantId, username: runtimeUsername }),
      'utf8',
    );
  } catch {
    /* best-effort persistence */
  }
}

/**
 * Set the operator's M365 password. Held in MAIN-process memory ONLY for this
 * session — never written to disk, logged, or returned to the renderer. Passing
 * an empty/undefined value clears it.
 */
export function setM365Password(password?: string): void {
  m365Password = password && password.length > 0 ? password : undefined;
}

function clientId(): string | undefined {
  return runtimeClientId || process.env.BENJII_M365_CLIENT_ID || DEFAULT_CLIENT_ID || undefined;
}

function authority(): string {
  const tenant = runtimeTenantId || process.env.BENJII_M365_TENANT_ID || DEFAULT_TENANT_ID || 'organizations';
  return `https://login.microsoftonline.com/${tenant}`;
}

/** Whether M365 auth is configured (a client id is present) or explicitly disabled. */
export function m365Configured(): { configured: boolean; disabled: boolean } {
  const disabled = process.env.BENJII_M365_AUTH_DISABLED === 'true';
  return { configured: Boolean(clientId()), disabled };
}

/** Current M365 config for the Settings window (client id + tenant + username are non-secret). */
export function getM365Config(): {
  clientId?: string;
  tenantId?: string;
  username?: string;
  hasPassword: boolean;
  disabled: boolean;
} {
  return {
    clientId: clientId(),
    tenantId: runtimeTenantId || process.env.BENJII_M365_TENANT_ID || DEFAULT_TENANT_ID,
    username: runtimeUsername,
    hasPassword: Boolean(m365Password),
    disabled: process.env.BENJII_M365_AUTH_DISABLED === 'true',
  };
}

/**
 * Run the up-front M365 sign-in. Returns the authenticated identity, or a
 * fail-closed result. When no client id is configured the app must not silently
 * proceed as an authenticated user — it returns authenticated:false with a clear
 * reason (unless BENJII_M365_AUTH_DISABLED=true is set for local dev).
 */
export async function m365Login(): Promise<M365Identity> {
  const { configured, disabled } = m365Configured();
  if (disabled) {
    return { authenticated: true, bypass: true, name: 'Local Dev (auth disabled)' };
  }
  if (!configured) {
    return {
      authenticated: false,
      error:
        'M365 sign-in is not configured. Enter your Microsoft 365 (Entra) application (client) ID ' +
        'in the Sign in dialog, or set BENJII_M365_CLIENT_ID, to sign in.',
    };
  }

  const redirectUri = process.env.BENJII_M365_REDIRECT_URI || DEFAULT_REDIRECT;
  const scopes = (process.env.BENJII_M365_SCOPES || DEFAULT_SCOPES.join(' ')).split(/\s+/).filter(Boolean);

  const config: Configuration = {
    auth: {
      clientId: clientId() as string,
      authority: authority(),
    },
  };
  const pca = new PublicClientApplication(config);

  // Username + password (ROPC) sign-in when the operator supplied both — no
  // browser popup. NOTE: ROPC does not support MFA / conditional access; the
  // password lives in main-process memory only. Falls back fail-closed on error.
  if (runtimeUsername && m365Password) {
    try {
      const result = await pca.acquireTokenByUsernamePassword({
        scopes,
        username: runtimeUsername,
        password: m365Password,
      });
      if (!result || !result.account) {
        return { authenticated: false, error: 'Token acquired but no account was returned.' };
      }
      return {
        authenticated: true,
        name: result.account.name,
        username: result.account.username,
        tenantId: result.account.tenantId,
        homeAccountId: result.account.homeAccountId,
        accessToken: result.accessToken,
      };
    } catch (err) {
      return {
        authenticated: false,
        error: `Username/password sign-in failed (fail-closed): ${err instanceof Error ? err.message : String(err)}`,
      };
    }
  }

  const cryptoProvider = new CryptoProvider();
  const { verifier, challenge } = await cryptoProvider.generatePkceCodes();

  const authCodeUrl = await pca.getAuthCodeUrl({
    scopes,
    redirectUri,
    codeChallenge: challenge,
    codeChallengeMethod: 'S256',
    prompt: 'select_account',
  });

  const authWindow = new BrowserWindow({
    width: 520,
    height: 680,
    title: 'KoreNation · Sign in with Microsoft 365',
    autoHideMenuBar: true,
    webPreferences: { nodeIntegration: false, contextIsolation: true },
  });

  try {
    const code = await new Promise<string>((resolve, reject) => {
      const onRedirect = (url: string) => {
        if (!url.startsWith(redirectUri)) return;
        const u = new URL(url);
        const err = u.searchParams.get('error');
        if (err) return reject(new Error(`${err}: ${u.searchParams.get('error_description') ?? ''}`));
        const c = u.searchParams.get('code');
        if (c) resolve(c);
      };
      authWindow.webContents.on('will-redirect', (_e, url) => onRedirect(url));
      authWindow.webContents.on('will-navigate', (_e, url) => onRedirect(url));
      authWindow.on('closed', () => reject(new Error('Sign-in window closed before completion.')));
      void authWindow.loadURL(authCodeUrl);
    });

    const result = await pca.acquireTokenByCode({ code, scopes, redirectUri, codeVerifier: verifier });
    if (!authWindow.isDestroyed()) authWindow.close();
    if (!result || !result.account) {
      return { authenticated: false, error: 'Token acquired but no account was returned.' };
    }
    return {
      authenticated: true,
      name: result.account.name,
      username: result.account.username,
      tenantId: result.account.tenantId,
      homeAccountId: result.account.homeAccountId,
      accessToken: result.accessToken,
    };
  } catch (err) {
    if (!authWindow.isDestroyed()) authWindow.close();
    return { authenticated: false, error: err instanceof Error ? err.message : String(err) };
  }
}
