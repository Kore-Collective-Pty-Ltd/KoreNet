// Microsoft 365 (Entra) sign-in for the Gadget portal via MSAL auth-code + PKCE.
// The SPA is a public client — no secret. Tokens are cached in sessionStorage
// and presented to the same-origin API as `Authorization: Bearer`, where the
// backend validates them through its Entra federation path (read-only AUDITOR).
import {
  InteractionRequiredAuthError,
  PublicClientApplication,
  type AccountInfo,
} from "@azure/msal-browser";

const CLIENT_ID =
  (import.meta.env?.VITE_ENTRA_CLIENT_ID as string | undefined) ??
  "0494b66a-82dc-4ead-a876-d0701cf4e027";
const TENANT_ID =
  (import.meta.env?.VITE_ENTRA_TENANT_ID as string | undefined) ??
  "c44685be-fd01-4433-a3b6-c46d3e11b82c";
const SCOPES = [
  (import.meta.env?.VITE_ENTRA_SCOPE as string | undefined) ??
    "api://korenet-api/access_as_user",
];

const REDIRECT_URI = () => window.location.origin;

let pcaPromise: Promise<PublicClientApplication> | null = null;

export function getPca(): Promise<PublicClientApplication> {
  if (!pcaPromise) {
    pcaPromise = (async () => {
      const pca = new PublicClientApplication({
        auth: {
          clientId: CLIENT_ID,
          authority: `https://login.microsoftonline.com/${TENANT_ID}`,
          redirectUri: REDIRECT_URI(),
          postLogoutRedirectUri: REDIRECT_URI(),
        },
        cache: { cacheLocation: "sessionStorage" },
      });
      await pca.initialize();
      return pca;
    })();
  }
  return pcaPromise;
}

/** Completes the redirect flow on app load; returns the signed-in account. */
export async function completeRedirect(): Promise<AccountInfo | null> {
  const pca = await getPca();
  const result = await pca.handleRedirectPromise();
  const account = result?.account ?? pca.getActiveAccount() ?? pca.getAllAccounts()[0] ?? null;
  if (account) pca.setActiveAccount(account);
  return account;
}

const reauthEvents = new EventTarget();
const REAUTH_REQUIRED = "m365-reauth-required";
// Claims challenge from the last interaction-required error; the interactive retry must carry it.
let pendingClaims: string | undefined;

/** Subscribes to "Microsoft needs fresh interaction" signals; returns an unsubscribe. */
export function onMicrosoftReauthRequired(listener: () => void): () => void {
  reauthEvents.addEventListener(REAUTH_REQUIRED, listener);
  return () => reauthEvents.removeEventListener(REAUTH_REQUIRED, listener);
}

/** Re-runs the interactive redirect for the cached account (e.g. Conditional Access). */
export async function renewMicrosoftSession(): Promise<void> {
  const pca = await getPca();
  const account = pca.getActiveAccount() ?? pca.getAllAccounts()[0] ?? undefined;
  await pca.acquireTokenRedirect({ scopes: SCOPES, account, claims: pendingClaims });
}


export async function signInWithMicrosoft(): Promise<void> {
  const pca = await getPca();
  await pca.loginRedirect({ scopes: SCOPES });
}

export async function signOutMicrosoft(): Promise<void> {
  const pca = await getPca();
  const account = pca.getActiveAccount() ?? pca.getAllAccounts()[0] ?? undefined;
  await pca.clearCache({ account });
  pca.setActiveAccount(null);
}

/**
 * Returns a Bearer token for API calls: the Entra access token when an M365
 * session is active, otherwise null (caller falls back to the KoreNet JWT in
 * session storage).
 */
export async function microsoftAccessToken(): Promise<string | null> {
  const pca = await getPca();
  const account = pca.getActiveAccount() ?? pca.getAllAccounts()[0] ?? null;
  if (!account) return null;
  try {
    const result = await pca.acquireTokenSilent({ scopes: SCOPES, account });
    pendingClaims = undefined;
    return result.accessToken;
  } catch (error) {
    if (error instanceof InteractionRequiredAuthError) {
      pendingClaims = error.claims || undefined;
      reauthEvents.dispatchEvent(new Event(REAUTH_REQUIRED));
      return null;
    }
    // eslint-disable-next-line no-console
    console.warn("M365 token acquisition failed", error);
    return null;
  }
}
