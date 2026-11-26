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
  koreId?: string;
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

/** Vector search over the shared Benjii memory (VectorMesh). Pass a precomputed
 * embedding `vector` for true semantic ranking; otherwise the server ranks the
 * raw query text. Fail-closed (no fabrication). */
export async function memorySearch(
  query: string,
  topK = 8,
  vector?: number[],
): Promise<{ ok: boolean; results?: unknown[]; error?: string; semantic?: boolean }> {
  const c = cfg();
  if (c.disabled) return { ok: false, error: 'shared memory disabled (dev)' };
  try {
    const body: Record<string, unknown> = { query, topK };
    if (vector && vector.length) body.vector = vector;
    const res = await request('POST', `${c.base}/api/v1/memory/${encodeURIComponent(c.namespace)}/search`, body);
    if (res.status < 200 || res.status >= 300) return { ok: false, error: `search HTTP ${res.status}` };
    const j = res.json as { results?: unknown[] } | null;
    return { ok: true, results: j?.results ?? (Array.isArray(j) ? j : []), semantic: Boolean(vector && vector.length) };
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
      koreId: process.env.BENJII_KOREID || undefined,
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

/** A single shared-memory change (put/delete) streamed to every connected window. */
export interface MemoryChange {
  key: string;
  value?: unknown;
  op?: 'put' | 'delete';
  author?: string;
  machine?: string;
  environment?: string;
  tags?: string[];
  updatedAt?: string;
}

/**
 * Fetch shared-memory changes since a cursor — the real-time sync feed. When the
 * VectorMesh exposes no cursor, a wall-clock timestamp is used so the next tick
 * only pulls newer changes. Fail-closed: errors never fabricate changes.
 */
export async function memoryChangesSince(
  cursor: string | null,
): Promise<{ ok: boolean; changes: MemoryChange[]; cursor?: string; error?: string }> {
  const c = cfg();
  if (c.disabled) return { ok: false, changes: [], error: 'shared memory disabled (dev)' };
  try {
    const q = cursor ? `?since=${encodeURIComponent(cursor)}` : '';
    const res = await request('GET', `${c.base}/api/v1/memory/${encodeURIComponent(c.namespace)}/changes${q}`);
    if (res.status < 200 || res.status >= 300) return { ok: false, changes: [], error: `changes HTTP ${res.status}` };
    const j = res.json as { changes?: MemoryChange[]; cursor?: string } | MemoryChange[] | null;
    const changes = Array.isArray(j) ? j : (j?.changes ?? []);
    const next = (Array.isArray(j) ? undefined : j?.cursor) ?? new Date().toISOString();
    return { ok: true, changes, cursor: next };
  } catch (err) {
    return { ok: false, changes: [], error: err instanceof Error ? err.message : String(err) };
  }
}

export interface MemorySyncEvents {
  onStatus?: (status: MemoryStatus) => void;
  onMemory?: (changes: MemoryChange[]) => void;
  onPresence?: (windows: PresenceWindow[]) => void;
}

/**
 * Real-time shared-memory + presence SYNC engine for the primary identity.
 *
 * A single short-interval loop keeps Benjii Prime PRESENT across all users
 * (presence heartbeat), streams shared-memory CHANGES (persistence + cross-user
 * awareness) to every connected window, and refreshes the live presence roster.
 * Fail-closed: transient errors update status and the loop simply retries next
 * tick — nothing is fabricated and the engine never throws into the caller.
 */
export class MemorySyncEngine {
  private timer?: ReturnType<typeof setInterval>;
  private cursor: string | null = null;
  private running = false;
  private ticking = false;
  private identity: { username?: string } | null = null;

  constructor(
    private readonly events: MemorySyncEvents = {},
    private readonly intervalMs = 5_000,
  ) {}

  isRunning(): boolean {
    return this.running;
  }

  setIdentity(identity: { username?: string } | null): void {
    this.identity = identity;
  }

  start(identity: { username?: string } | null): void {
    this.identity = identity;
    if (this.running || cfg().disabled) return;
    this.running = true;
    void this.tick(); // sync immediately, then on the interval
    this.timer = setInterval(() => void this.tick(), this.intervalMs);
    // Never keep the process alive purely for the sync loop.
    (this.timer as { unref?: () => void }).unref?.();
  }

  stop(): void {
    this.running = false;
    if (this.timer) {
      clearInterval(this.timer);
      this.timer = undefined;
    }
  }

  private async tick(): Promise<void> {
    if (!this.running || this.ticking) return;
    this.ticking = true;
    try {
      // 1) Presence heartbeat — keep this window + the primary identity live.
      await registerPresence(this.identity).catch(() => undefined);
      // 2) Status refresh (connectivity to the shared VectorMesh).
      const status = await memoryPing().catch(() => memoryStatus());
      this.events.onStatus?.(status);
      if (!status.connected) return; // fail-closed; retry next tick
      // 3) Stream shared-memory changes (persistence + cross-user awareness).
      const chg = await memoryChangesSince(this.cursor);
      if (chg.ok) {
        if (chg.cursor) this.cursor = chg.cursor;
        if (chg.changes.length) this.events.onMemory?.(chg.changes);
      }
      // 4) Refresh the live presence roster (who else is connected).
      const pres = await listPresence();
      if (pres.ok) this.events.onPresence?.(pres.windows);
    } finally {
      this.ticking = false;
    }
  }
}

