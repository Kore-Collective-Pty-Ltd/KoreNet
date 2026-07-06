import { BrowserWindow } from 'electron';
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

function authority(): string {
  const tenant = process.env.BENJII_M365_TENANT_ID || 'organizations';
  return `https://login.microsoftonline.com/${tenant}`;
}

/** Whether M365 auth is configured (a client id is present) or explicitly disabled. */
export function m365Configured(): { configured: boolean; disabled: boolean } {
  const disabled = process.env.BENJII_M365_AUTH_DISABLED === 'true';
  return { configured: Boolean(process.env.BENJII_M365_CLIENT_ID), disabled };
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
        'M365 sign-in is not configured. Set BENJII_M365_CLIENT_ID (Entra public-client app id) ' +
        'to require Microsoft 365 login, or BENJII_M365_AUTH_DISABLED=true for local dev.',
    };
  }

  const redirectUri = process.env.BENJII_M365_REDIRECT_URI || DEFAULT_REDIRECT;
  const scopes = (process.env.BENJII_M365_SCOPES || DEFAULT_SCOPES.join(' ')).split(/\s+/).filter(Boolean);

  const config: Configuration = {
    auth: {
      clientId: process.env.BENJII_M365_CLIENT_ID as string,
      authority: authority(),
    },
  };
  const pca = new PublicClientApplication(config);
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
