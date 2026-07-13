/**
 * JwksKeyResolver — resolves a JWT signing public key by `kid` from an OpenID
 * Connect JWKS endpoint (Microsoft Entra by default). Returns SPKI PEM so it
 * plugs directly into `JwtVerifier.keyResolver`.
 *
 * Fail-closed:
 *  - unknown `kid` triggers exactly one forced refresh; still unknown -> throws.
 *  - only RSA (`kty: "RSA"`) signing keys are accepted; anything else throws.
 *  - a non-2xx JWKS/discovery response, or malformed body, throws.
 *
 * No secret material is stored: only public keys are fetched, and they come
 * from the issuer's published JWKS — never from Key Vault or inline config.
 */

import { createPublicKey } from "node:crypto";

interface JsonWebKey {
  kty?: string;
  kid?: string;
  use?: string;
  alg?: string;
  n?: string;
  e?: string;
}

interface JwksDocument {
  keys?: readonly JsonWebKey[];
}

export interface JwksKeyResolverConfig {
  /** OIDC issuer, e.g. https://login.microsoftonline.com/<tenant>/v2.0 */
  readonly issuer: string;
  /** Explicit JWKS URI. When omitted it is discovered from the issuer. */
  readonly jwksUri?: string | undefined;
  /** Cache TTL for fetched keys, ms. Default 1h. */
  readonly ttlMs?: number;
  /** Minimum interval between forced refreshes, ms. Default 60s. */
  readonly minRefreshIntervalMs?: number;
  /** Injectable fetch + clock for tests. */
  readonly fetchImpl?: typeof fetch;
  readonly now?: () => number;
}

export class JwksResolutionError extends Error {
  constructor(reason: string) {
    super(`jwks resolution failed: ${reason}`);
    this.name = "JwksResolutionError";
  }
}

export class JwksKeyResolver {
  private readonly ttlMs: number;
  private readonly minRefreshIntervalMs: number;
  private readonly fetchImpl: typeof fetch;
  private readonly now: () => number;
  private readonly cache = new Map<string, { pem: string; at: number }>();
  private resolvedJwksUri: string | undefined;
  private lastRefreshAt = 0;

  constructor(private readonly cfg: JwksKeyResolverConfig) {
    this.ttlMs = cfg.ttlMs ?? 3_600_000;
    this.minRefreshIntervalMs = cfg.minRefreshIntervalMs ?? 60_000;
    this.fetchImpl = cfg.fetchImpl ?? fetch;
    this.now = cfg.now ?? (() => Date.now());
    this.resolvedJwksUri = cfg.jwksUri;
  }

  /** Resolve the SPKI PEM for a `kid`, refreshing once on a cache miss. */
  async resolve(kid: string): Promise<string> {
    const cached = this.cache.get(kid);
    if (cached && this.now() - cached.at < this.ttlMs) return cached.pem;

    await this.refresh();
    const fresh = this.cache.get(kid);
    if (!fresh) throw new JwksResolutionError(`no signing key for kid ${kid}`);
    return fresh.pem;
  }

  private async refresh(): Promise<void> {
    if (this.now() - this.lastRefreshAt < this.minRefreshIntervalMs) {
      return; // rate-limit refreshes to protect the JWKS endpoint
    }
    this.lastRefreshAt = this.now();

    const jwksUri = await this.jwksUri();
    const doc = await this.fetchJson<JwksDocument>(jwksUri);
    if (!doc.keys || doc.keys.length === 0) {
      throw new JwksResolutionError("empty JWKS document");
    }

    const at = this.now();
    for (const jwk of doc.keys) {
      if (!jwk.kid || jwk.kty !== "RSA" || !jwk.n || !jwk.e) continue;
      if (jwk.use && jwk.use !== "sig") continue;
      const pem = createPublicKey({ key: jwk as import("node:crypto").JsonWebKey, format: "jwk" })
        .export({ type: "spki", format: "pem" })
        .toString();
      this.cache.set(jwk.kid, { pem, at });
    }
  }

  private async jwksUri(): Promise<string> {
    if (this.resolvedJwksUri) return this.resolvedJwksUri;
    const discovery = `${this.cfg.issuer.replace(/\/$/, "")}/.well-known/openid-configuration`;
    const meta = await this.fetchJson<{ jwks_uri?: string }>(discovery);
    if (!meta.jwks_uri) {
      throw new JwksResolutionError("discovery document missing jwks_uri");
    }
    this.resolvedJwksUri = meta.jwks_uri;
    return this.resolvedJwksUri;
  }

  private async fetchJson<T>(url: string): Promise<T> {
    let res: Response;
    try {
      res = await this.fetchImpl(url, { headers: { accept: "application/json" } });
    } catch (err) {
      throw new JwksResolutionError(`fetch ${url}: ${(err as Error).message}`);
    }
    if (!res.ok) {
      throw new JwksResolutionError(`fetch ${url}: HTTP ${res.status}`);
    }
    return (await res.json()) as T;
  }
}
