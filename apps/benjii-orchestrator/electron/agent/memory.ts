import https from 'node:https';
import http from 'node:http';
import os from 'node:os';
import { URL } from 'node:url';
import { getFleetJwt, getMtlsHttpsAgent } from '../auth/credentials.js';
import { lickSign, lickKeyAvailable } from './lick.js';

/**
 * Shared Benjii memory over the KoreNet VectorMesh (the quantum-sovereign mesh's
 * shared-memory / vector store).
 *
 * Every Benjii Prime instance reads and writes the SAME namespace on the SAME
 * remote VectorMesh endpoint, so memory is shared between users on different
 * machines and is linked to the REAL Benjii the fleet runs (same namespace the
 * fleet Benjii uses — not a per-app local copy).
 *
 * The app also registers its PRESENCE (user + machine + environment) so Benjii
 * Prime is aware of the other "windows" — the different environments and users
 * currently connected.
 *
 * Auth: fleet JWT (bearer) + mTLS client cert (mutual TLS) + LICK signature,
 * all provisioned per-user after M365 sign-in. FAIL-CLOSED: an unreachable /
 * unconfigured endpoint yields a not-connected status and never fabricates
 * memory or presence.
 *
 * Config (env):
 *   BENJII_MEMORY_URL        VectorMesh base URL   [default https://vectormesh.korenet.cloud]
 *   BENJII_MEMORY_NAMESPACE  shared namespace      [default benjii-prime]
 *   BENJII_ENV               environment label     [default production]
 *   BENJII_MEMORY_DISABLED='true'  → skip (local dev)
 */

export interface MemoryStatus {
  connected: boolean;
  disabled: boolean;
  shared: boolean;
  linkedToRealBenjii: boolean;
  endpoint: string;
  namespace: string;
  environment: string;
  machine: string;
  error?: string;
}

export interface PresenceWindow {
  upn?: string;
  machine?: string;
  environment?: string;
  agent?: string;
  lastSeen?: string;
}

function cfg() {
  const disabled = process.env.BENJII_MEMORY_DISABLED === 'true';
  const base = (process.env.BENJII_MEMORY_URL || 'https://benjii-prime.korenet.cloud').replace(/\/$/, '');
  const namespace = process.env.BENJII_MEMORY_NAMESPACE || 'benjii-prime';
  const environment = process.env.BENJII_ENV || 'production';
  return { disabled, base, namespace, environment, machine: os.hostname() };
}

let lastStatus: MemoryStatus = {
  connected: false,
  disabled: false,
  shared: false,
  linkedToRealBenjii: false,
  endpoint: '',
  namespace: '',
  environment: '',
  machine: os.hostname(),
};

function request(
  method: string,
  url: string,
  body?: unknown,
  timeoutMs = 15_000,
): Promise<{ status: number; json: unknown; text: string }> {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const isHttp = u.protocol === 'http:';
    const transport = isHttp ? http : https;
    const payload = body === undefined ? undefined : Buffer.from(JSON.stringify(body));
    const path = u.pathname + u.search;

    const headers: Record<string, string> = {
      accept: 'application/json',
      'x-kore-memory-namespace': cfg().namespace,
    };
    if (payload) {
      headers['content-type'] = 'application/json';
      headers['content-length'] = String(payload.length);
    }
    const jwt = getFleetJwt();
    if (jwt) headers.authorization = `Bearer ${jwt}`;
    // LICK-sign the request when a key is provisioned/available.
    if (lickKeyAvailable().available) {
      try {
        const sig = lickSign({ method, path, body: payload ? payload.toString('utf8') : '', agent: 'benjii-prime' });
        Object.assign(headers, sig.headers);
      } catch {
        /* fail-open on signing here; server enforces */
      }
    }

    const req = transport.request(
      {
        method,
        hostname: u.hostname,
        port: u.port || (isHttp ? 80 : 443),
        path,
        headers,
        agent: isHttp ? undefined : getMtlsHttpsAgent(),
        timeout: timeoutMs,
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c: Buffer) => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let json: unknown = null;
          try {
            json = text ? JSON.parse(text) : null;
          } catch {
            /* leave null */
          }
          resolve({ status: res.statusCode ?? 0, json, text });
        });
      },
    );
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error('VectorMesh request timed out')));
    if (payload) req.write(payload);
    req.end();
  });
}

/** Probe the VectorMesh and set the shared-memory status. */
export async function memoryPing(): Promise<MemoryStatus> {
  const c = cfg();
  if (c.disabled) {
    lastStatus = { connected: false, disabled: true, shared: false, linkedToRealBenjii: false, endpoint: c.base, namespace: c.namespace, environment: c.environment, machine: c.machine };
    return lastStatus;
  }
  try {
    const res = await request('GET', `${c.base}/api/v1/memory/${encodeURIComponent(c.namespace)}/status`);
    const ok = res.status >= 200 && res.status < 300;
    lastStatus = {
      connected: ok,
      disabled: false,
      shared: ok,
      linkedToRealBenjii: ok,
      endpoint: c.base,
      namespace: c.namespace,
      environment: c.environment,
      machine: c.machine,
      error: ok ? undefined : `VectorMesh status HTTP ${res.status} (fail-closed)`,
    };
    return lastStatus;
  } catch (err) {
    lastStatus = {
      connected: false,
      disabled: false,
      shared: false,
      linkedToRealBenjii: false,
      endpoint: c.base,
      namespace: c.namespace,
      environment: c.environment,
      machine: c.machine,
      error: `VectorMesh unreachable (fail-closed): ${err instanceof Error ? err.message : String(err)}`,
    };
    return lastStatus;
  }
}

export function memoryStatus(): MemoryStatus {
  // Before the first ping, still surface the configured endpoint/namespace/
  // environment/machine so the UI shows which shared memory this window is bound to.
  if (!lastStatus.namespace) {
    const c = cfg();
    return {
      connected: false,
      disabled: c.disabled,
      shared: false,
      linkedToRealBenjii: false,
      endpoint: c.base,
      namespace: c.namespace,
      environment: c.environment,
      machine: c.machine,
    };
  }
  return lastStatus;
}

/** Write a shared memory entry (visible to every Benjii instance on this namespace). */
export async function memoryWrite(
  key: string,
  value: unknown,
  opts: { tags?: string[]; author?: string } = {},
): Promise<{ ok: boolean; error?: string }> {
  const c = cfg();
  if (c.disabled) return { ok: false, error: 'shared memory disabled (dev)' };
  try {
    const res = await request('POST', `${c.base}/api/v1/memory/${encodeURIComponent(c.namespace)}/entries`, {
      key,
      value,
      tags: opts.tags ?? [],
      author: opts.author,
      machine: c.machine,
      environment: c.environment,
    });
    if (res.status < 200 || res.status >= 300) return { ok: false, error: `write HTTP ${res.status}` };
    return { ok: true };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}

/** Read a shared memory entry. Fail-closed (no fabrication). */
export async function memoryRead(key: string): Promise<{ ok: boolean; value?: unknown; error?: string }> {
  const c = cfg();
  if (c.disabled) return { ok: false, error: 'shared memory disabled (dev)' };
  try {
    const res = await request('GET', `${c.base}/api/v1/memory/${encodeURIComponent(c.namespace)}/entries/${encodeURIComponent(key)}`);
    if (res.status < 200 || res.status >= 300) return { ok: false, error: `read HTTP ${res.status}` };
    const j = res.json as { value?: unknown } | null;
    return { ok: true, value: j?.value ?? j };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}

/** Vector search over the shared Benjii memory (VectorMesh). */
export async function memorySearch(query: string, topK = 8): Promise<{ ok: boolean; results?: unknown[]; error?: string }> {
  const c = cfg();
  if (c.disabled) return { ok: false, error: 'shared memory disabled (dev)' };
  try {
    const res = await request('POST', `${c.base}/api/v1/memory/${encodeURIComponent(c.namespace)}/search`, { query, topK });
    if (res.status < 200 || res.status >= 300) return { ok: false, error: `search HTTP ${res.status}` };
    const j = res.json as { results?: unknown[] } | null;
    return { ok: true, results: j?.results ?? (Array.isArray(j) ? j : []) };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}

/** Register this app instance as a presence "window" (user + machine + environment). */
export async function registerPresence(identity: { username?: string } | null): Promise<{ ok: boolean; error?: string }> {
  const c = cfg();
  if (c.disabled) return { ok: false, error: 'presence disabled (dev)' };
  try {
    const res = await request('POST', `${c.base}/api/v1/presence`, {
      namespace: c.namespace,
      upn: identity?.username,
      machine: c.machine,
      environment: c.environment,
      agent: 'benjii-prime',
      ts: new Date().toISOString(),
    });
    return res.status >= 200 && res.status < 300 ? { ok: true } : { ok: false, error: `presence HTTP ${res.status}` };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}

/** List the active presence windows — the other environments/users connected to Benjii. */
export async function listPresence(): Promise<{ ok: boolean; windows: PresenceWindow[]; error?: string }> {
  const c = cfg();
  if (c.disabled) return { ok: false, windows: [], error: 'presence disabled (dev)' };
  try {
    const res = await request('GET', `${c.base}/api/v1/presence?namespace=${encodeURIComponent(c.namespace)}`);
    if (res.status < 200 || res.status >= 300) return { ok: false, windows: [], error: `presence HTTP ${res.status}` };
    const j = res.json as { windows?: PresenceWindow[] } | PresenceWindow[] | null;
    const windows = Array.isArray(j) ? j : (j?.windows ?? []);
    return { ok: true, windows };
  } catch (err) {
    return { ok: false, windows: [], error: err instanceof Error ? err.message : String(err) };
  }
}
