import { beforeEach, describe, expect, it, vi } from "vitest";

const pca = vi.hoisted(() => ({
  initialize: vi.fn(async () => undefined),
  handleRedirectPromise: vi.fn(),
  getActiveAccount: vi.fn(),
  getAllAccounts: vi.fn(),
  setActiveAccount: vi.fn(),
  acquireTokenSilent: vi.fn(),
  acquireTokenRedirect: vi.fn(async () => undefined),
  clearCache: vi.fn(async () => undefined),
}));

vi.mock("@azure/msal-browser", () => {
  class InteractionRequiredAuthError extends Error {
    claims = "";
  }
  return {
    InteractionRequiredAuthError,
    PublicClientApplication: vi.fn(() => pca),
  };
});

import { InteractionRequiredAuthError } from "@azure/msal-browser";
import {
  completeRedirect,
  microsoftAccessToken,
  onMicrosoftReauthRequired,
  renewMicrosoftSession,
  signOutMicrosoft,
} from "./auth";

const account = { homeAccountId: "a", username: "alice@example.com" };

beforeEach(() => {
  vi.clearAllMocks();
  pca.handleRedirectPromise.mockResolvedValue(null);
  pca.getActiveAccount.mockReturnValue(null);
  pca.getAllAccounts.mockReturnValue([]);
});

describe("Microsoft 365 auth", () => {
  it("restores a cached account after reload and marks it active", async () => {
    pca.getAllAccounts.mockReturnValue([account]);
    await expect(completeRedirect()).resolves.toBe(account);
    expect(pca.setActiveAccount).toHaveBeenCalledWith(account);
  });

  it("returns null when no Microsoft account is cached", async () => {
    await expect(completeRedirect()).resolves.toBeNull();
    expect(pca.setActiveAccount).not.toHaveBeenCalled();
  });

  it("signals re-authentication when silent renewal needs interaction", async () => {
    pca.getActiveAccount.mockReturnValue(account);
    pca.acquireTokenSilent.mockRejectedValue(new InteractionRequiredAuthError("interaction_required", "consent"));
    const listener = vi.fn();
    const unsubscribe = onMicrosoftReauthRequired(listener);
    await expect(microsoftAccessToken()).resolves.toBeNull();
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
    await microsoftAccessToken();
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("renews via an interactive redirect for the cached account", async () => {
    pca.getActiveAccount.mockReturnValue(account);
    await renewMicrosoftSession();
    expect(pca.acquireTokenRedirect).toHaveBeenCalledWith(
      expect.objectContaining({ account, scopes: ["api://korenet-api/access_as_user"] }),
    );
  });

  it("forwards the Entra claims challenge to the interactive retry", async () => {
    pca.getActiveAccount.mockReturnValue(account);
    const challenge = '{"access_token":{"acrs":{"essential":true,"value":"c1"}}}';
    const error = new InteractionRequiredAuthError("interaction_required", "claims");
    error.claims = challenge;
    pca.acquireTokenSilent.mockRejectedValue(error);
    await microsoftAccessToken();
    await renewMicrosoftSession();
    expect(pca.acquireTokenRedirect).toHaveBeenCalledWith(
      expect.objectContaining({ account, claims: challenge }),
    );
  });

  it("clears the cache and active account on sign-out", async () => {
    pca.getActiveAccount.mockReturnValue(account);
    await signOutMicrosoft();
    expect(pca.clearCache).toHaveBeenCalledWith({ account });
    expect(pca.setActiveAccount).toHaveBeenCalledWith(null);
  });
});
