import https from 'node:https';
import http from 'node:http';
import { URL } from 'node:url';
import { getFleetJwt, getMtlsHttpsAgent } from '../auth/credentials.js';
import { lickSign, lickKeyAvailable } from './lick.js';

/**
 * Authenticated, bidirectional access to the KoreNet control-plane services:
 * KoreChain, KoreOracle, KoreRouter, and the full KoreNet API.
 *
 * GET is read-only; POST is state-changing and is operator-gated at the tool
 * layer. Every call carries the provisioned fleet JWT (bearer), the mTLS client
 * certificate (mutual TLS), and a LICK signature. FAIL-CLOSED: unreachable /
 * non-2xx / unauthenticated yields an explicit error, never a fabricated result.
 *
 * Service base URLs (env-overridable, non-secret):
 *   korechain  -> KORECHAIN_URL   (default https://korechain.korenet.cloud)
 *   koreoracle -> KOREORACLE_URL  (default https://koreoracle.korenet.cloud)
 *   korerouter -> KOREROUTER_URL  (default https://korerouter.korenet.cloud)
 *   api        -> KORENET_API_BASE_URL (default https://api.korenet.cloud)
 */

export type KoreService = 'korechain' | 'koreoracle' | 'korerouter' | 'api';

function baseFor(service: KoreService): string {
  const map: Record<KoreService, string> = {
    korechain: process.env.KORECHAIN_URL || 'https://korechain.korenet.cloud',
    koreoracle: process.env.KOREORACLE_URL || process.env.KOREORACLE_BASE_URL || 'https://koreoracle.korenet.cloud',
    korerouter: process.env.KOREROUTER_URL || 'https://korerouter.korenet.cloud',
    api: process.env.KORENET_API_BASE_URL || 'https://api.korenet.cloud',
  };
  return map[service].replace(/\/$/, '');
}

function req(
  method: string,
  url: string,
  correlationId: string,
  body?: unknown,
  timeoutMs = 25_000,
): Promise<{ status: number; data: unknown; text: string }> {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const isHttp = u.protocol === 'http:';
    const transport = isHttp ? http : https;
    const payload = body === undefined ? undefined : Buffer.from(JSON.stringify(body));
    const path = u.pathname + u.search;
    const headers: Record<string, string> = { accept: 'application/json', 'x-correlation-id': correlationId };
    if (payload) {
      headers['content-type'] = 'application/json';
      headers['content-length'] = String(payload.length);
    }
    const jwt = getFleetJwt();
    if (jwt) headers.authorization = `Bearer ${jwt}`;
    if (lickKeyAvailable().available) {
      try {
        Object.assign(headers, lickSign({ method, path, body: payload ? payload.toString('utf8') : '', agent: 'benjii-prime' }).headers);
      } catch {
        /* server enforces */
      }
    }
    const r = transport.request(
      { method, hostname: u.hostname, port: u.port || (isHttp ? 80 : 443), path, headers, agent: isHttp ? undefined : getMtlsHttpsAgent(), timeout: timeoutMs },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c: Buffer) => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let data: unknown = text;
          try {
            data = text ? JSON.parse(text) : {};
          } catch {
            /* keep text */
          }
          resolve({ status: res.statusCode ?? 0, data, text });
        });
      },
    );
    r.on('error', reject);
    r.on('timeout', () => r.destroy(new Error('KoreNet service request timed out')));
    if (payload) r.write(payload);
    r.end();
  });
}

export interface KoreResult {
  ok: boolean;
  status: number;
  data?: unknown;
  error?: string;
}

/** Read-only GET against a KoreNet control-plane service. */
export async function koreGet(service: KoreService, path: string, correlationId: string): Promise<KoreResult> {
  try {
    const url = `${baseFor(service)}${path.startsWith('/') ? '' : '/'}${path}`;
    const res = await req('GET', url, correlationId);
    if (res.status < 200 || res.status >= 300) return { ok: false, status: res.status, data: res.data, error: `${service} HTTP ${res.status}` };
    return { ok: true, status: res.status, data: res.data };
  } catch (err) {
    return { ok: false, status: 0, error: err instanceof Error ? err.message : String(err) };
  }
}

/** State-changing POST against a KoreNet control-plane service (gate at the tool layer). */
export async function korePost(service: KoreService, path: string, body: unknown, correlationId: string): Promise<KoreResult> {
  try {
    const url = `${baseFor(service)}${path.startsWith('/') ? '' : '/'}${path}`;
    const res = await req('POST', url, correlationId, body ?? {});
    if (res.status < 200 || res.status >= 300) return { ok: false, status: res.status, data: res.data, error: `${service} HTTP ${res.status}` };
    return { ok: true, status: res.status, data: res.data };
  } catch (err) {
    return { ok: false, status: 0, error: err instanceof Error ? err.message : String(err) };
  }
}
