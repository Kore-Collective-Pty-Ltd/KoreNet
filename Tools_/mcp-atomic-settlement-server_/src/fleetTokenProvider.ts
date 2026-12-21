/**
 * KoreNet fleet JWT provider — service-to-service WRITE path authentication.
 *
 * Follows the established acmTokenProvider pattern (mcp-compliance-mesh-server):
 * this service proves its identity to the jwt-issuance-service with a projected
 * Kubernetes ServiceAccount token (audience "jwt-issuance"), and receives a
 * short-lived RS256 fleet JWT (issuer https://auth.korenet.cloud, audience
 * korenet-fleet) which the KoreNet .NET API validates against the issuance
 * service's public key on its default bearer scheme.
 *
 * Fail-closed by construction: no caller token, no issuance, or unexpected
 * claims -> throw -> the API call is never made. There is no anonymous or
 * static-secret fallback beyond the explicit operator-provided bearer override.
 *
 * Adds two things the raw pattern did not have:
 *   - configurable role (writes need execution_agent, reads assist)
 *   - expiry-aware caching: tokens are minted for 300s; they are reused until
 *     CACHE_REFRESH_MARGIN_MS before expiry, with a single in-flight mint so
 *     concurrent tool calls never stampede the issuer.
 */

import { readFile } from 'node:fs/promises';

export type FleetTokenProviderOptions = {
  /** Operator override — skips issuance entirely (break-glass / local dev). */
  explicitBearer?: string;
  issuanceUrl: string;
  subject: string;
  audience: string;
  role: string;
  timeoutMs: number;
  /** Projected ServiceAccount token (audience jwt-issuance) proving this caller to the issuer. */
  callerTokenFile: string;
};

type MintedToken = {
  token: string;
  /** Unix epoch milliseconds at which the token expires. */
  expiresAtMs: number;
};

/** Refresh when this close to expiry — covers clock skew plus in-flight request time. */
const CACHE_REFRESH_MARGIN_MS = 30_000;

let cached: MintedToken | undefined;
let inFlight: Promise<MintedToken> | undefined;

/** Decode the exp claim of a JWT without verifying it (the API verifies; we only cache). */
function decodeExpiryMs(token: string): number {
  const parts = token.split('.');
  if (parts.length !== 3) throw new Error('Minted fleet token is not a three-part JWT');
  const payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf8')) as { exp?: unknown };
  if (typeof payload.exp !== 'number' || payload.exp <= 0) {
    throw new Error('Minted fleet token has no numeric exp claim');
  }
  return payload.exp * 1000;
}

async function mintFleetToken(options: FleetTokenProviderOptions): Promise<MintedToken> {
  let callerToken: string;
  try {
    callerToken = (await readFile(options.callerTokenFile, 'utf8')).trim();
  } catch (err) {
    throw new Error(`JWT issuance caller token unreadable at ${options.callerTokenFile}: ${err instanceof Error ? err.message : String(err)}`);
  }
  if (!callerToken) throw new Error(`JWT issuance caller token empty at ${options.callerTokenFile}`);

  const response = await fetch(`${options.issuanceUrl.replace(/\/+$/, '')}/auth/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', Authorization: `Bearer ${callerToken}` },
    body: JSON.stringify({
      subject: options.subject,
      role: options.role,
      expiresInSeconds: 300,
      audience: options.audience,
    }),
    signal: AbortSignal.timeout(options.timeoutMs),
  });
  const text = await response.text();
  if (!response.ok) {
    throw new Error(`JWT issuance failed with HTTP ${response.status}: ${text.slice(0, 500)}`);
  }

  const body = JSON.parse(text) as {
    access_token?: unknown;
    claims?: { aud?: unknown; iss?: unknown };
  };
  if (typeof body.access_token !== 'string' || !body.access_token) {
    throw new Error('JWT issuance response did not contain access_token');
  }
  if (body.claims?.aud !== options.audience || body.claims?.iss !== 'https://auth.korenet.cloud') {
    throw new Error(
      `JWT issuance returned unexpected claims: iss=${String(body.claims?.iss)} aud=${String(body.claims?.aud)}`,
    );
  }
  return { token: body.access_token, expiresAtMs: decodeExpiryMs(body.access_token) };
}

/**
 * Returns a valid fleet bearer token, reusing the cached token until it is
 * within CACHE_REFRESH_MARGIN_MS of expiry. Concurrent callers share a single
 * in-flight mint. Any failure throws — callers must surface it honestly and
 * never fall back to an unauthenticated call.
 */
export async function getFleetBearerToken(options: FleetTokenProviderOptions): Promise<string> {
  if (options.explicitBearer) return options.explicitBearer;

  const now = Date.now();
  if (cached && cached.expiresAtMs - CACHE_REFRESH_MARGIN_MS > now) {
    return cached.token;
  }

  if (!inFlight) {
    inFlight = mintFleetToken(options)
      .then((minted) => {
        // Never cache a token that is already inside the refresh margin —
        // treat it as valid for this call only by returning it but not caching.
        cached = minted.expiresAtMs - CACHE_REFRESH_MARGIN_MS > Date.now() ? minted : undefined;
        return minted;
      })
      .finally(() => {
        inFlight = undefined;
      });
  }
  const minted = await inFlight;
  return minted.token;
}

/** Test hook — clears the module-level token cache. */
export function resetFleetTokenCacheForTests(): void {
  cached = undefined;
  inFlight = undefined;
}
