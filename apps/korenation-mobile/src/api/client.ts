import Constants from 'expo-constants';

import type { MeshEvent, OrchestratePlan, PrimeStatus } from '../types';

/**
 * benjii-prime API client.
 *
 * Mobile cannot run the desktop app's local MCP mesh / Electron main, so the
 * KoreNation app talks to the deployed benjii-prime FastAPI over HTTPS
 * (services/benjii-prime/app.py). Every call is fail-safe: network/backend errors
 * surface as a typed result instead of throwing, mirroring how the desktop shows a
 * boot error rather than crashing.
 *
 * SHADOW ONLY: /api/v1/prime/orchestrate returns a plan whose commit/arm steps are
 * GATED PROPOSALS (confirmation phrase + PNR preflight). This client never sends a
 * confirmation phrase and never executes a runbook.
 */

const DEFAULT_BASE = 'https://benjii-prime.korenet.cloud';

function baseUrl(): string {
  const fromExtra = (Constants.expoConfig?.extra as { apiBaseUrl?: string } | undefined)?.apiBaseUrl;
  return (fromExtra || DEFAULT_BASE).replace(/\/+$/, '');
}

const TIMEOUT_MS = 12000;

async function fetchJson<T>(
  path: string,
  init?: RequestInit,
): Promise<{ ok: true; data: T } | { ok: false; error: string; status?: number }> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(`${baseUrl()}${path}`, {
      ...init,
      signal: controller.signal,
      headers: { 'content-type': 'application/json', accept: 'application/json', ...(init?.headers ?? {}) },
    });
    const text = await res.text();
    if (!res.ok) {
      return { ok: false, error: `HTTP ${res.status}`, status: res.status };
    }
    return { ok: true, data: (text ? JSON.parse(text) : {}) as T };
  } catch (e) {
    const msg = e instanceof Error ? (e.name === 'AbortError' ? 'timeout' : e.message) : 'network error';
    return { ok: false, error: msg };
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  base: baseUrl,

  async status(): Promise<PrimeStatus> {
    const health = await fetchJson<{ status?: string }>('/health');
    if (!health.ok) {
      return { reachable: false, detail: health.error };
    }
    const op = await fetchJson<{ operational?: boolean; state?: string }>('/api/v1/prime/operational');
    return {
      reachable: true,
      status: health.data.status ?? 'healthy',
      operational: op.ok ? Boolean(op.data.operational ?? true) : undefined,
      detail: op.ok ? op.data.state : undefined,
    };
  },

  /**
   * Ask Benjii Prime to plan an objective. The free-text message becomes the
   * objective and a single inferred read/shadow step; the backend classifies each
   * step and returns gated proposals for anything that would commit or arm.
   */
  async orchestrate(
    objective: string,
  ): Promise<{ ok: true; plan: OrchestratePlan } | { ok: false; error: string }> {
    const body = JSON.stringify({
      objective,
      steps: [{ action: objective, domain: 'observability', kind: 'read', params: {} }],
    });
    const res = await fetchJson<OrchestratePlan>('/api/v1/prime/orchestrate', { method: 'POST', body });
    if (!res.ok) return { ok: false, error: res.error };
    return { ok: true, plan: res.data };
  },

  async meshEvents(): Promise<MeshEvent[]> {
    const res = await fetchJson<{ records?: MeshEvent[]; events?: MeshEvent[] }>('/api/v1/mesh/records?limit=50');
    if (!res.ok) return [];
    return res.data.records ?? res.data.events ?? [];
  },
};
