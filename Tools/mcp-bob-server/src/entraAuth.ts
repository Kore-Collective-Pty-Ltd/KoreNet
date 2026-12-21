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
import { createPublicKey, verify } from 'node:crypto';
import type { NextFunction, Request, Response } from 'express';

type JwtHeader = { alg?: string; kid?: string };
type JwtPayload = {
  iss?: string;
  aud?: string | string[];
  exp?: number;
  nbf?: number;
  sub?: string;
};
type Jwk = { kid?: string; kty?: string; n?: string; e?: string };
type JwksDocument = { keys?: Jwk[] };

const JWKS_TTL_MS = 60 * 60 * 1000;
const CLOCK_SKEW_MS = 60 * 1000;

export function entraAuthEnabled(): boolean {
  if ((process.env['MCP_ENTRA_AUTH_DISABLED'] ?? '').trim().toLowerCase() === 'true') return false;
  return Boolean((process.env['ENTRA_TENANT_ID'] ?? '').trim());
}

export function createEntraAuth() {
  const tenantId = (process.env['ENTRA_TENANT_ID'] ?? '').trim();
  const audience = (process.env['ENTRA_AUDIENCE'] ?? '').trim();
  const issuer = (process.env['ENTRA_ISSUER'] ?? '').trim()
    || `https://login.microsoftonline.com/${tenantId}/v2.0`;
  const jwksUrl = `https://login.microsoftonline.com/${tenantId}/discovery/v2.0/keys`;

  if (!tenantId || !audience) {
    throw new Error('entra auth enabled but ENTRA_TENANT_ID/ENTRA_AUDIENCE missing');
  }

  let jwksCache: { fetchedAt: number; keys: Map<string, Jwk> } | undefined;

  async function jwks(): Promise<Map<string, Jwk>> {
    if (jwksCache && Date.now() - jwksCache.fetchedAt < JWKS_TTL_MS) return jwksCache.keys;
    const res = await fetch(jwksUrl, { signal: AbortSignal.timeout(10_000) });
    if (!res.ok) throw new Error(`jwks fetch failed: http ${res.status}`);
    const doc = (await res.json()) as JwksDocument;
    const keys = new Map<string, Jwk>();
    for (const key of doc.keys ?? []) if (key.kid) keys.set(key.kid, key);
    jwksCache = { fetchedAt: Date.now(), keys };
    return keys;
  }

  function decodeSegment<T>(segment: string): T {
    return JSON.parse(Buffer.from(segment, 'base64url').toString('utf8')) as T;
  }

  function audienceMatches(aud: string | string[] | undefined): boolean {
    if (aud === undefined) return false;
    const claim = Array.isArray(aud) ? aud : [aud];
    return claim.some((value) => value === audience);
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
      const [encodedHeader, encodedPayload, encodedSignature] = parts;
      const headerJson = decodeSegment<JwtHeader>(encodedHeader);
      if (headerJson.alg !== 'RS256' || !headerJson.kid) throw new Error('unsupported token header');
      const jwk = (await jwks()).get(headerJson.kid);
      if (!jwk?.n || !jwk.e) throw new Error('unknown signing key');
      const key = createPublicKey({ key: { kty: 'RSA', n: jwk.n, e: jwk.e }, format: 'jwk' });
      const valid = verify('RSA-SHA256', Buffer.from(`${encodedHeader}.${encodedPayload}`), key, Buffer.from(encodedSignature, 'base64url'));
      if (!valid) throw new Error('bad signature');
      const payload = decodeSegment<JwtPayload>(encodedPayload);
      const now = Date.now();
      if (payload.iss !== issuer) throw new Error('issuer mismatch');
      if (!audienceMatches(payload.aud)) throw new Error('audience mismatch');
      if (payload.exp !== undefined && now > payload.exp * 1000 + CLOCK_SKEW_MS) throw new Error('token expired');
      if (payload.nbf !== undefined && now < payload.nbf * 1000 - CLOCK_SKEW_MS) throw new Error('token not yet valid');
      if (!payload.sub) throw new Error('missing subject');
      (req as Request & { entra?: JwtPayload }).entra = payload;
      next();
    } catch (error: unknown) {
      if (error instanceof Error && error.message.startsWith('jwks fetch failed')) {
        res.status(503).json({ error: 'identity provider unreachable' });
        return;
      }
      res.status(401).json({ error: `token rejected: ${error instanceof Error ? error.message : 'invalid'}` });
    }
  };
}
