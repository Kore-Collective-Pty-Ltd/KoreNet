/**
 * CRM case + incident management for Benjii Prime.
 *
 * Talks to the KoreNet CRM API over HTTPS (KORENET_API_BASE_URL). Reads (list/get)
 * are safe; opens/updates are STATE-CHANGING and are gated at the tool layer
 * (operator confirmation). Fail-closed: a non-2xx / unreachable endpoint returns
 * an explicit error — it never fabricates a case/incident id or status.
 *
 * Auth: the signed-in user's provisioned fleet JWT (from the M365 credential
 * broker) is used as the bearer when present, falling back to KORENET_API_TOKEN
 * (env / Key Vault). When the user has a provisioned mTLS client certificate,
 * calls are made with mutual TLS. Nothing is hardcoded.
 */
import https from 'node:https';
import { URL } from 'node:url';
import { getFleetJwt, getMtlsHttpsAgent } from '../auth/credentials.js';

function baseUrl(): string {
  // CRM cases/incidents are served by the Benjii Prime control plane
  // (services/benjii-prime/app.py /api/v1/crm/{cases|incidents}). Override with
  // BENJII_CRM_URL; falls back to the benjii-prime default.
  return (process.env.BENJII_CRM_URL || 'https://benjii-prime.korenet.cloud').replace(/\/$/, '');
}

function authHeaders(correlationId: string): Record<string, string> {
  const h: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Correlation-Id': correlationId,
  };
  const tok = getFleetJwt() ?? process.env.KORENET_API_TOKEN;
  if (tok) h.Authorization = `Bearer ${tok}`;
  return h;
}

async function call(
  method: string,
  path: string,
  correlationId: string,
  body?: unknown,
): Promise<{ ok: boolean; status: number; data: unknown; error?: string }> {
  return new Promise((resolve) => {
    const u = new URL(`${baseUrl()}${path}`);
    const payload = body === undefined ? undefined : Buffer.from(JSON.stringify(body));
    const headers = authHeaders(correlationId);
    if (payload) headers['Content-Length'] = String(payload.length);
    const req = https.request(
      {
        method,
        hostname: u.hostname,
        port: u.port || 443,
        path: u.pathname + u.search,
        headers,
        agent: getMtlsHttpsAgent(), // mutual TLS when a client cert is provisioned
        timeout: 20_000,
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c: Buffer) => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let data: unknown = text;
          try {
            data = text ? JSON.parse(text) : {};
          } catch {
            /* keep raw text */
          }
          const status = res.statusCode ?? 0;
          if (status < 200 || status >= 300) {
            resolve({ ok: false, status, data, error: `HTTP ${status} on ${method} ${path}` });
          } else {
            resolve({ ok: true, status, data });
          }
        });
      },
    );
    req.on('error', (err) => resolve({ ok: false, status: 0, data: null, error: err instanceof Error ? err.message : String(err) }));
    req.on('timeout', () => req.destroy(new Error('CRM request timed out')));
    if (payload) req.write(payload);
    req.end();
  });
}

export type CrmKind = 'case' | 'incident';

function collectionPath(kind: CrmKind): string {
  return kind === 'case' ? '/api/v1/crm/cases' : '/api/v1/crm/incidents';
}

export function crmList(kind: CrmKind, correlationId: string, query?: Record<string, string>) {
  const qs = query && Object.keys(query).length ? `?${new URLSearchParams(query).toString()}` : '';
  return call('GET', `${collectionPath(kind)}${qs}`, correlationId);
}

export function crmGet(kind: CrmKind, id: string, correlationId: string) {
  return call('GET', `${collectionPath(kind)}/${encodeURIComponent(id)}`, correlationId);
}

export function crmOpen(kind: CrmKind, payload: Record<string, unknown>, correlationId: string) {
  return call('POST', collectionPath(kind), correlationId, { ...payload, correlationId });
}

export function crmUpdate(kind: CrmKind, id: string, patch: Record<string, unknown>, correlationId: string) {
  return call('PATCH', `${collectionPath(kind)}/${encodeURIComponent(id)}`, correlationId, { ...patch, correlationId });
}
