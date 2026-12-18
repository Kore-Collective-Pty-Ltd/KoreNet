import {
  InteractionRequiredAuthError,
  PublicClientApplication,
  type AccountInfo,
  type Configuration,
} from '@azure/msal-browser';

interface AuthConfig {
  enabled: boolean;
  clientId: string;
  tenantId: string;
  authority: string;
  audience: string;
  scopes: string[];
  redirectUri: string;
}

let config: AuthConfig | null = null;
let client: PublicClientApplication | null = null;
let account: AccountInfo | null = null;
let ready: Promise<void> | null = null;

async function loadConfig(): Promise<AuthConfig> {
  const response = await fetch('/api/auth/config', { headers: { accept: 'application/json' } });
  if (!response.ok) throw new Error(`auth config -> ${response.status}`);
  const value = (await response.json()) as AuthConfig;
  if (
    value.enabled &&
    (!value.clientId || !value.tenantId || !value.authority || !value.audience || !value.scopes?.length)
  ) {
    throw new Error('auth config is incomplete');
  }
  return value;
}

export function initAuth(): Promise<void> {
  if (ready) return ready;
  ready = (async () => {
    config = await loadConfig();
    if (!config.enabled) return;

    const msalConfig: Configuration = {
      auth: {
        clientId: config.clientId,
        authority: config.authority,
        redirectUri: config.redirectUri,
        navigateToLoginRequestUrl: true,
      },
      cache: { cacheLocation: 'localStorage' },
    };
    client = new PublicClientApplication(msalConfig);
    await client.initialize();
    const result = await client.handleRedirectPromise();
    account = result?.account ?? client.getAllAccounts()[0] ?? null;
  })();
  return ready;
}

export function isAuthEnabled(): boolean {
  return config?.enabled === true;
}

export function currentUser(): string | null {
  return account?.username ?? null;
}

export async function signIn(): Promise<void> {
  await initAuth();
  if (!client || !config?.enabled) return;
  await client.loginRedirect({ scopes: config.scopes });
}

export async function signOut(): Promise<void> {
  if (!client || !config?.enabled) return;
  await client.logoutRedirect({ account: account ?? undefined });
}

export async function getAuthHeader(): Promise<Record<string, string>> {
  await initAuth();
  if (!config?.enabled) return {};
  if (!client || !account) throw new Error('Microsoft 365 sign-in is required');

  try {
    const result = await client.acquireTokenSilent({ scopes: config.scopes, account });
    if (!result.accessToken) throw new Error('Microsoft 365 returned an empty access token');
    return { Authorization: `Bearer ${result.accessToken}` };
  } catch (error) {
    if (error instanceof InteractionRequiredAuthError) {
      await client.acquireTokenRedirect({ scopes: config.scopes, account });
    }
    throw error;
  }
}