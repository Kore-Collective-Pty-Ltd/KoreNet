/**
 * CRM case + incident management for Benjii Prime.
 *
 * Talks to the KoreNet CRM API over HTTPS (KORENET_API_BASE_URL). Reads (list/get)
 * are safe; opens/updates are STATE-CHANGING and are gated at the tool layer
 * (operator confirmation). Fail-closed: a non-2xx / unreachable endpoint returns
 * an explicit error — it never fabricates a case/incident id or status.
 *
 * Auth: a bearer token from KORENET_API_TOKEN (env / Key Vault) when present;
 * never hardcoded.
 */

function baseUrl(): string {
  return (process.env.KORENET_API_BASE_URL || 'https://api.korenet.cloud').replace(/\/$/, '');
}

function authHeaders(correlationId: string): Record<string, string> {
  const h: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Correlation-Id': correlationId,
  };
  const tok = process.env.KORENET_API_TOKEN;
  if (tok) h.Authorization = `Bearer ${tok}`;
  return h;
}

async function call(
  method: string,
  path: string,
  correlationId: string,
  body?: unknown,
): Promise<{ ok: boolean; status: number; data: unknown; error?: string }> {
  const url = `${baseUrl()}${path}`;
  try {
    const res = await fetch(url, {
      method,
      headers: authHeaders(correlationId),
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await res.text();
    let data: unknown = text;
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      /* keep raw text */
    }
    if (!res.ok) {
      return { ok: false, status: res.status, data, error: `HTTP ${res.status} on ${method} ${path}` };
    }
    return { ok: true, status: res.status, data };
  } catch (err) {
    return { ok: false, status: 0, data: null, error: err instanceof Error ? err.message : String(err) };
  }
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
