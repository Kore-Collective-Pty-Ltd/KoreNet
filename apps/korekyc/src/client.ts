import { Capacitor } from '@capacitor/core';
import type { CasePage, CaseRecord, Configuration, EvidenceKind, Profile } from './types';

const configuredBase = import.meta.env.VITE_KYC_API_URL as string | undefined;
export const apiBase = (Capacitor.isNativePlatform() ? localStorage.getItem('korekyc.apiOrigin') : null)
  || configuredBase?.replace(/\/$/, '') || '';
if (apiBase && new URL(apiBase).protocol !== 'https:') throw new Error('KoreKYC API must use HTTPS');

export function saveApiOrigin(value: string) {
  const url = new URL(value);
  if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash || url.pathname !== '/') {
    throw new ApiError('https_service_origin_required');
  }
  localStorage.setItem('korekyc.apiOrigin', url.origin);
  window.location.reload();
}

let accessToken: string | null = null;
let sessionGeneration = 0;
let sessionRequests = new AbortController();
export function setAccessToken(value: string | null) {
  if (value === accessToken && value !== null) return;
  accessToken = value;
  sessionGeneration += 1;
  sessionRequests.abort();
  sessionRequests = new AbortController();
  clearPendingRequests();
  window.dispatchEvent(new Event('korekyc:session-changed'));
}

export function getSessionGeneration() { return sessionGeneration; }
export function hasAccessToken() { return accessToken !== null; }
function checkSession(generation: number) {
  if (generation !== sessionGeneration) throw new ApiError('stale_session');
}

export class ApiError extends Error {
  constructor(public code: string, public correlationId?: string, public status?: number) {
    super(code.replaceAll('_', ' '));
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const generation = sessionGeneration;
  if (Capacitor.isNativePlatform() && !apiBase) throw new ApiError('android_api_not_configured');
  const headers = new Headers(options.headers);
  headers.set('X-Correlation-Id', crypto.randomUUID());
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  if (typeof options.body === 'string') headers.set('Content-Type', 'application/json');
  let response: Response;
  try {
    response = await fetch(`${apiBase}${path}`, { ...options, headers, cache: 'no-store', credentials: 'omit',
      signal: AbortSignal.any([sessionRequests.signal, options.signal || AbortSignal.timeout(30000)]) });
  } catch { checkSession(generation); throw new ApiError('connection_unavailable_retry_same_action'); }
  checkSession(generation);
  if (!response.ok) {
    const body = await response.json().catch(() => ({ code: 'request_failed' }));
    checkSession(generation);
    if (response.status === 401) setAccessToken(null);
    throw new ApiError(body.code || 'request_failed', body.correlationId, response.status);
  }
  const result = response.status === 204 ? undefined
    : response.headers.get('Content-Type')?.startsWith('image/') ? await response.blob() : await response.json();
  checkSession(generation);
  return result as T;
}

const requestKeys = new Map<string, string>();
export function clearPendingRequests() { requestKeys.clear(); }
async function write<T>(path: string, body: Profile | object | Blob, revision?: number, method = 'POST') {
  const generation = sessionGeneration;
  if (!accessToken) throw new ApiError('sign_in_required', undefined, 401);
  const bytes = body instanceof Blob ? await body.arrayBuffer() : new TextEncoder().encode(JSON.stringify(body));
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
    .map(value => value.toString(16).padStart(2, '0')).join('');
  checkSession(generation);
  const fingerprint = `${method}:${path}:${revision}:${digest}`;
  const key = requestKeys.get(fingerprint) || crypto.randomUUID();
  requestKeys.set(fingerprint, key);
  const headers: Record<string, string> = { 'Idempotency-Key': key };
  if (revision !== undefined) headers['If-Match'] = String(revision);
  if (body instanceof Blob) headers['Content-Type'] = body.type;
  const result = await api<T>(path, { method, headers, body: body instanceof Blob ? body : JSON.stringify(body) });
  requestKeys.delete(fingerprint);
  return result;
}

export const kyc = {
  config: () => api<Configuration>('/api/config'),
  session: () => api<{ roles: string[] }>('/api/session'),
  list: (review: boolean) => api<CaseRecord[]>(`/api/cases${review ? '?review=true' : ''}`),
  page: (review: boolean, cursor = '', status = '') => api<CasePage>(`/api/cases/page?${new URLSearchParams({
    review: String(review), limit: '25', ...(cursor ? { cursor } : {}), ...(status ? { status } : {}),
  })}`),
  get: (id: string) => api<CaseRecord>(`/api/cases/${id}`),
  create: (profile: Profile, noticeVersion: string) => write<CaseRecord>('/api/cases', {
    profile, noticeVersion, consent: true, biometricConsent: true,
  }),
  update: (record: CaseRecord, profile: Profile) => write<CaseRecord>(`/api/cases/${record.id}`, profile, record.revision, 'PATCH'),
  upload: (record: CaseRecord, kind: EvidenceKind, blob: Blob) => write<CaseRecord>(`/api/cases/${record.id}/evidence/${kind}`, blob, record.revision),
  submit: (record: CaseRecord) => write<CaseRecord>(`/api/cases/${record.id}/submit`, {}, record.revision),
  withdraw: (record: CaseRecord, reason: string) => write<CaseRecord>(`/api/cases/${record.id}/withdraw`, { reason }, record.revision),
  deleteDraft: (record: CaseRecord) => write<void>(`/api/cases/${record.id}`, {}, record.revision, 'DELETE'),
  hold: (record: CaseRecord, active: boolean, reason: string) => write<{ id: string; revision: number; legalHold: { active: boolean; updatedAt: string } }>(
    `/api/cases/${record.id}/legal-hold`, { active, reason }, record.revision, 'PATCH'),
  verify: (record: CaseRecord, poll = false) => write<CaseRecord>(`/api/cases/${record.id}/verify${poll ? '/poll' : ''}`, {}, record.revision),
  review: (record: CaseRecord, decision: string, reason: string) => write<CaseRecord>(`/api/cases/${record.id}/review`, {
    decision, reason, documentaryReviewAcknowledged: true,
  }, record.revision),
};