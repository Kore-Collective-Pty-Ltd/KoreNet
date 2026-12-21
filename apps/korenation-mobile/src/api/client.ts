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

/** Sovereign SharePoint docs site the generators + migration tooling publish to. */
const DEFAULT_DOCS_URL = 'https://4one7.sharepoint.com/sites/Docs';

function baseUrl(): string {
  const fromExtra = (Constants.expoConfig?.extra as { apiBaseUrl?: string } | undefined)?.apiBaseUrl;
  return (fromExtra || DEFAULT_BASE).replace(/\/+$/, '');
}

function docsUrl(): string {
  const x = (Constants.expoConfig?.extra as { sharepointDocsUrl?: string } | undefined)?.sharepointDocsUrl;
  return x || DEFAULT_DOCS_URL;
}

function docsSyncUrl(): string {
  const x = (Constants.expoConfig?.extra as { docsSyncUrl?: string } | undefined)?.docsSyncUrl;
  // The benjii-prime FastAPI implements POST /api/v1/docs/sync (real Graph-backed
  // SharePoint publish, fail-closed). Default to the same base as every other call.
  return x || `${baseUrl()}/api/v1/docs/sync`;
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
  docs: docsUrl,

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

  /**
   * Full Devin autonomous-engineering capability, embedded in the APK.
   *
   * The phone cannot run the desktop app's local hands (files/terminal/git), so a
   * Devin engineering objective is dispatched to Benjii Prime's control plane as
   * the canonical Devin lifecycle (plan → implement → test → review → build →
   * commit → deploy). Benjii Prime drives the session through the deployed
   * devin-mcp integration; plan/implement/test/review run autonomously in SHADOW,
   * while build/commit/deploy come back as GATED proposals (confirmation phrase +
   * PNR preflight). The app NEVER sends a confirmation phrase and never executes a
   * runbook — identical fail-closed posture to the desktop `devin_task` tool.
   */
  async devinTask(
    objective: string,
  ): Promise<{ ok: true; plan: OrchestratePlan } | { ok: false; error: string }> {
    const dv = { devin: true };
    const steps = [
      { action: `Plan: decompose "${objective}" into an implementation plan`, domain: 'engineering', kind: 'shadow', params: { phase: 'plan', ...dv } },
      { action: `Implement: write the code for "${objective}"`, domain: 'engineering', kind: 'shadow', params: { phase: 'implement', ...dv } },
      { action: 'Test: run the unit and integration test suite', domain: 'engineering', kind: 'shadow', params: { phase: 'test', ...dv } },
      { action: 'Review: self-review the diff against KoreNet doctrine', domain: 'engineering', kind: 'shadow', params: { phase: 'review', ...dv } },
      { action: 'Build: build the image/artifact (ACR)', domain: 'engineering', kind: 'commit', params: { phase: 'build', ...dv } },
      { action: 'Commit: propose the commit and open a pull request', domain: 'engineering', kind: 'commit', params: { phase: 'commit', ...dv } },
      { action: 'Deploy: roll out to the cluster via a gated runbook', domain: 'engineering', kind: 'commit', params: { phase: 'deploy', ...dv } },
    ];
    const body = JSON.stringify({ objective: `Devin autonomous engineering — ${objective}`, steps });
    const res = await fetchJson<OrchestratePlan>('/api/v1/prime/orchestrate', { method: 'POST', body });
    if (!res.ok) return { ok: false, error: res.error };
    return { ok: true, plan: res.data };
  },

  async meshEvents(): Promise<MeshEvent[]> {
    const res = await fetchJson<{ records?: MeshEvent[]; events?: MeshEvent[] }>('/api/v1/mesh/records?limit=50');
    if (!res.ok) return [];
    return res.data.records ?? res.data.events ?? [];
  },

  /**
   * Read-only situation report for one operational desk. Fail-closed: a backend
   * error surfaces honestly and never fabricates a brief.
   */
  async deskBrief(slug: string): Promise<{ ok: boolean; detail: string }> {
    const res = await fetchJson<{ brief?: string; detail?: string; status?: string }>(
      `/api/v1/prime/desk-brief/${encodeURIComponent(slug)}`,
    );
    if (!res.ok) return { ok: false, detail: res.error };
    return { ok: true, detail: res.data.brief ?? res.data.detail ?? res.data.status ?? 'no brief available' };
  },

  /**
   * Trigger the KoreNet docs-sync service that publishes generated documents to the
   * sovereign SharePoint docs site. Fail-closed: an unreachable/erroring endpoint
   * reports the failure and NEVER fakes a sync (mirrors the desktop syncSharePoint).
   */
  async syncSharePoint(): Promise<{ ok: boolean; detail: string }> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    try {
      const res = await fetch(docsSyncUrl(), {
        method: 'POST',
        signal: controller.signal,
        headers: { 'content-type': 'application/json', accept: 'application/json' },
        body: JSON.stringify({ source: 'korenation-mobile' }),
      });
      const text = await res.text();
      if (!res.ok) return { ok: false, detail: `HTTP ${res.status}` };
      let detail = 'sync triggered';
      try {
        const j = text ? (JSON.parse(text) as { detail?: string; status?: string }) : {};
        detail = j.detail ?? j.status ?? detail;
      } catch {
        /* keep default detail */
      }
      return { ok: true, detail };
    } catch (e) {
      const msg = e instanceof Error ? (e.name === 'AbortError' ? 'timeout' : e.message) : 'network error';
      return { ok: false, detail: msg };
    } finally {
      clearTimeout(timer);
    }
  },
};
