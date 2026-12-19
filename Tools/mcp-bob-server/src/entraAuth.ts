/**
 * EntraAuth — express middleware validating Microsoft Entra ID bearer tokens
 * (RS256 via the tenant JWKS endpoint) for the bob-server HTTP transport.
 *
 * The connected M365/Entra login IS the access level: any valid token issued
 * by the configured tenant for the configured audience is accepted (signed-in
 * = full access, per platform decision). Fail-closed: missing/expired/bad
 * tokens get 401; JWKS fetch failures get 503 (never silently allow).
 *
 * Config (env):
 *   ENTRA_TENANT_ID   — Entra tenant GUID (required to enable)
 *   ENTRA_AUDIENCE    — expected `aud` (app/client id or api:// URI)
 *   ENTRA_ISSUER      — optional override; default
 *                       https://login.microsoftonline.com/<tenant>/v2.0
 *   MCP_ENTRA_AUTH_DISABLED=true — explicit opt-out (logs a warning at boot)
 */

import { createPublicKey, verify as cryptoVerify } from 'node:crypto';
import type { NextFunction, Request, Response } from 'express';

interface Jwk {
  kid?: string;
  kty?: string;
  n?: string;
  e?: string;
  alg?: string;
  use?: string;
}

interface JwtPayload {
  iss?: string;
  aud?: string | string[];
  exp?: number;
  nbf?: number;
  sub?: string;
  scp?: string;
  scope?: string;
  roles?: string[];
  appid?: string;
  azp?: string;
  oid?: string;
}

const JWKS_TTL_MS = 60 * 60 * 1000;
const CLOCK_SKEW_MS = 60 * 1000;

export function entraAuthEnabled(): boolean {
  if ((process.env['MCP_ENTRA_AUTH_DISABLED'] ?? '').trim().toLowerCase() === 'true') return false;
  return Boolean((process.env['ENTRA_TENANT_ID'] ?? '').trim());
}

export function createEntraAuth(): (req: Request, res: Response, next: NextFunction) => Promise<void> {
  const tenantId = (process.env['ENTRA_TENANT_ID'] ?? '').trim();
  const audience = (process.env['ENTRA_AUDIENCE'] ?? '').trim();
  const issuerOverride = (process.env['ENTRA_ISSUER'] ?? '').trim();
  const acceptedIssuers = new Set(issuerOverride ? [issuerOverride] : [
    `https://login.microsoftonline.com/${tenantId}/v2.0`,
    // AKS workload-identity client-credentials tokens for this resource are
    // v1 tokens and use the v1 STS issuer form.
    `https://sts.windows.net/${tenantId}/`,
  ]);
  const jwksUrl = `https://login.microsoftonline.com/${tenantId}/discovery/v2.0/keys`;

  if (!tenantId || !audience) {
    throw new Error('entra auth enabled but ENTRA_TENANT_ID/ENTRA_AUDIENCE missing');
  }

  let jwksCache: { fetchedAt: number; keys: Map<string, Jwk> } | undefined;

  async function jwks(): Promise<Map<string, Jwk>> {
    if (jwksCache && Date.now() - jwksCache.fetchedAt < JWKS_TTL_MS) return jwksCache.keys;
    const res = await fetch(jwksUrl, { signal: AbortSignal.timeout(10_000) });
    if (!res.ok) throw new Error(`jwks fetch failed: http ${res.status}`);
    const doc = (await res.json()) as { keys?: Jwk[] };
    const keys = new Map<string, Jwk>();
    for (const k of doc.keys ?? []) if (k.kid) keys.set(k.kid, k);
    jwksCache = { fetchedAt: Date.now(), keys };
    return keys;
  }

  function decodeSegment<T>(seg: string): T {
    return JSON.parse(Buffer.from(seg, 'base64url').toString('utf8')) as T;
  }

  function audienceMatches(aud: string | string[] | undefined): boolean {
    if (aud === undefined) return false;
    const allowed = new Set([audience]);
    if (audience.startsWith('api://')) {
      allowed.add(audience.slice('api://'.length));
    } else {
      allowed.add(`api://${audience}`);
    }
    const claim = Array.isArray(aud) ? aud : [aud];
    return claim.some((a) => allowed.has(a));
  }

  return async (req: Request, res: Response, next: NextFunction): Promise<void> => {
    const header = req.headers.authorization ?? '';
    const token = header.startsWith('Bearer ') ? header.slice(7).trim() : '';
    if (!token) {
      res.status(401).json({ error: 'missing bearer token — Entra sign-in required' });
      return;
    }
    try {
      const parts = token.split('.');
      if (parts.length !== 3) throw new Error('malformed token');
      const [h, p, s] = parts as [string, string, string];
      const headerJson = decodeSegment<{ alg?: string; kid?: string }>(h);
      if (headerJson.alg !== 'RS256' || !headerJson.kid) throw new Error('unsupported token header');
      const jwk = (await jwks()).get(headerJson.kid);
      if (!jwk) throw new Error('unknown signing key');
      const key = createPublicKey({ key: { kty: 'RSA', n: jwk.n, e: jwk.e }, format: 'jwk' });
      const valid = cryptoVerify('RSA-SHA256', Buffer.from(`${h}.${p}`), key, Buffer.from(s, 'base64url'));
      if (!valid) throw new Error('bad signature');
      const payload = decodeSegment<JwtPayload>(p);
      const now = Date.now();
      if (!payload.iss || !acceptedIssuers.has(payload.iss)) throw new Error('issuer mismatch');
      if (!audienceMatches(payload.aud)) throw new Error('audience mismatch');
      if (payload.exp !== undefined && now > payload.exp * 1000 + CLOCK_SKEW_MS) throw new Error('token expired');
      if (payload.nbf !== undefined && now < payload.nbf * 1000 - CLOCK_SKEW_MS) throw new Error('token not yet valid');
      if (!payload.sub && !payload.appid && !payload.azp && !payload.oid) {
        throw new Error('missing subject or client identity');
      }
      (req as Request & { entra?: JwtPayload }).entra = payload;
      next();
    } catch (e) {
      if (e instanceof Error && e.message.startsWith('jwks fetch failed')) {
        res.status(503).json({ error: 'identity provider unreachable' });
        return;
      }
      res.status(401).json({ error: `token rejected: ${e instanceof Error ? e.message : 'invalid'}` });
    }
  };
}
