import { User, UserManager, OidcClient, WebStorageStateStore, InMemoryWebStorage } from 'oidc-client-ts';
import { Capacitor, type PluginListenerHandle } from '@capacitor/core';
import { App } from '@capacitor/app';
import { Browser } from '@capacitor/browser';
import type { Configuration } from './types';
import { setAccessToken } from './client';

type AuthSession = {
  manager: UserManager; client: OidcClient; stateStore: WebStorageStateStore;
  redirectUri: string; native: boolean; generation: number; pending: boolean;
  processing: boolean; seen: Set<string>; listeners: PluginListenerHandle[];
  queue: Promise<void>; changed: (signedIn: boolean) => void; failed: (error: unknown) => void;
};
let session: AuthSession | null = null;

function serialize(current: AuthSession, action: () => Promise<void>) {
  const result = current.queue.then(action);
  current.queue = result.catch(() => undefined);
  return result;
}

async function clearPending(current: AuthSession) {
  for (const key of await current.stateStore.getAllKeys()) await current.stateStore.remove(key);
}

function invalidate(current: AuthSession) {
  current.generation++;
  current.pending = false;
  if (session === current) { setAccessToken(null); current.changed(false); }
}

async function finishCallback(current: AuthSession, url: string) {
  let callback: URL;
  try { callback = new URL(url); } catch { return; }
  const expected = new URL(current.redirectUri);
  if (callback.protocol !== expected.protocol || callback.host !== expected.host ||
      callback.pathname !== expected.pathname || callback.username || callback.password || callback.hash) return;
  const states = callback.searchParams.getAll('state');
  if (states.length !== 1 || !states[0] || current.seen.has(states[0])) return;
  const state = states[0];
  current.seen.add(state);
  if (current.seen.size > 32) current.seen.delete(current.seen.values().next().value!);
  const generation = current.generation;
  await serialize(current, async () => {
    if (session !== current || generation !== current.generation) return;
    current.processing = true;
    try {
      if (!await current.stateStore.get(state)) throw new Error('Sign-in has expired. Please sign in again.');
      const response = await current.client.processSigninResponse(url);
      if (session !== current || generation !== current.generation) return;
      const user = new User(response);
      if (!user.access_token || !Number.isFinite(user.expires_at) || user.expired !== false) {
        throw new Error('Sign-in did not return a valid expiring access token');
      }
      await current.manager.storeUser(user);
      await current.manager.events.load(user, false);
      if (session !== current || generation !== current.generation) return;
      setAccessToken(user.access_token);
      current.changed(true);
      current.pending = false;
    } catch (error) {
      if (session === current && generation === current.generation) {
        invalidate(current);
        await current.manager.removeUser();
        current.failed(error);
      }
    } finally {
      await clearPending(current);
      current.processing = false;
      if (current.native) {
        try { await Browser.close(); }
        catch { current.failed(new Error('Could not close the sign-in browser')); }
      }
    }
  });
}

export async function initializeAuth(config: Configuration, changed: (signedIn: boolean) => void, failed: (error: unknown) => void) {
  if (session) {
    const previous = session;
    invalidate(previous);
    await serialize(previous, async () => { await previous.manager.removeUser(); await clearPending(previous); });
    await Promise.all(previous.listeners.map(listener => listener.remove()));
    session = null;
  }
  if (!config.authority || !config.clientId || !config.scope || !config.webRedirectUri) return;
  const native = Capacitor.isNativePlatform();
  const stateStore = new WebStorageStateStore({ prefix: 'korekyc.oidc.', store: window.sessionStorage });
  const settings = {
    authority: config.authority, client_id: config.clientId,
    redirect_uri: native ? config.nativeRedirectUri : config.webRedirectUri,
    response_type: 'code', scope: config.scope, automaticSilentRenew: false,
    loadUserInfo: false, userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
    stateStore,
    monitorSession: false,
  };
  const current: AuthSession = {
    manager: new UserManager(settings), client: new OidcClient(settings), stateStore,
    redirectUri: settings.redirect_uri, native, generation: 0, pending: false, processing: false,
    seen: new Set(), listeners: [], queue: Promise.resolve(), changed, failed,
  };
  session = current;
  current.manager.events.addAccessTokenExpired(() => {
    if (session === current) void signOut().catch(failed);
  });
  if (native) {
    current.listeners.push(await App.addListener('appUrlOpen', ({ url }) => {
      void finishCallback(current, url).catch(failed);
    }));
    current.listeners.push(await Browser.addListener('browserFinished', () => {
      if (session === current && current.pending && !current.processing) void signOut().catch(failed);
    }));
    current.listeners.push(await App.addListener('appStateChange', ({ isActive }) => {
      if (isActive && session === current) void current.manager.getUser().then(user => {
        if (session === current && user?.expired) return signOut();
      }).catch(failed);
    }));
    const launch = await App.getLaunchUrl();
    if (launch?.url) await finishCallback(current, launch.url);
  } else if (window.location.pathname === '/auth/callback') {
    try { await finishCallback(current, window.location.href); }
    catch (error) { failed(error); }
    finally { window.history.replaceState({}, '', '/'); }
  }
}

export async function signIn() {
  if (!session) throw new Error('Sign-in is not configured');
  const current = session;
  await serialize(current, async () => {
    await clearPending(current);
    await current.manager.signinRedirect({ redirectMethod: 'assign' });
  });
}

export async function nativeSignIn(_config: Configuration) {
  if (!session) throw new Error('Sign-in is not configured');
  const current = session;
  const generation = current.generation;
  await serialize(current, async () => {
    if (session !== current || generation !== current.generation || current.pending) return;
    await clearPending(current);
    try {
      const request = await current.client.createSigninRequest({ request_type: 'si:r' });
      if (session !== current || generation !== current.generation) { await clearPending(current); return; }
      current.pending = true;
      await Browser.open({ url: request.url });
    } catch (error) {
      invalidate(current);
      await current.manager.removeUser();
      await clearPending(current);
      throw error;
    }
  });
}

export async function signOut() {
  setAccessToken(null);
  const current = session;
  if (!current) return;
  invalidate(current);
  await serialize(current, async () => { await current.manager.removeUser(); await clearPending(current); });
  if (current.native) {
    try { await Browser.close(); }
    catch { current.failed(new Error('Could not close the sign-in browser')); }
  }
}