/**
 * JwtVerifier — JWT verification. Default algorithm is RS256 (Entra), with the
 * signing public key resolved by `kid` from a JWKS/Key Vault-backed resolver
 * (never inline). An OPT-IN, default-off HS256 mode (shared secret from Key
 * Vault via `hmacKeyResolver`) exists only for interop with the current KoreNet
 * HS256 token scheme; it must be explicitly enabled via `algorithms`. Fails
 * closed on any defect: bad signature, wrong issuer/audience, expiry, or an
 * algorithm not on the allow-list. This is the AuthN decision point.
 */

import {
  createHmac,
  createPublicKey,
  timingSafeEqual,
  verify as cryptoVerify,
} from "node:crypto";

import type { Clock, JwtVerifierPort } from "../core/ports";

export interface JwtVerifierConfig {
  readonly issuer: string;
  readonly audience: string | readonly string[];
  /** Resolve a signing public key (PEM or JWK) by `kid`. From JWKS/Key Vault. */
  readonly keyResolver: (kid: string) => Promise<string>;
  /** Allowed signature algorithms. Default: RS256 only (doctrine target). */
  readonly algorithms?: readonly string[];
  /**
   * Resolve the shared HMAC secret for HS256. Only invoked when "HS256" is on
   * the `algorithms` allow-list. From Key Vault — never inline.
   */
  readonly hmacKeyResolver?: () => Promise<Buffer>;
  /** Allowed clock skew for exp/nbf, ms. */
  readonly clockSkewMs?: number;
}

interface JwtHeader {
  alg: string;
  kid?: string;
  typ?: string;
}
interface JwtPayload {
  sub?: string;
  iss?: string;
  aud?: string | string[];
  exp?: number;
  nbf?: number;
  scp?: string;
  scope?: string;
  roles?: string[];
}

export class JwtVerificationError extends Error {
  constructor(readonly reason: string) {
    super(`jwt verification failed: ${reason}`);
    this.name = "JwtVerificationError";
  }
}

export class JwtVerifier implements JwtVerifierPort {
  private readonly skew: number;

  constructor(
    private readonly clock: Clock,
    private readonly cfg: JwtVerifierConfig,
  ) {
    this.skew = cfg.clockSkewMs ?? 60_000;
  }

  async verify(
    token: string,
  ): Promise<{ subject: string; scopes: readonly string[] }> {
    const parts = token.split(".");
    if (parts.length !== 3) throw new JwtVerificationError("malformed token");
    const [headerB64, payloadB64, sigB64] = parts as [string, string, string];

    const header = decodeJson<JwtHeader>(headerB64);
    const allowedAlgs = this.cfg.algorithms ?? ["RS256"];
    if (!allowedAlgs.includes(header.alg)) {
      throw new JwtVerificationError(`unsupported alg ${header.alg}`);
    }

    // Signature check (fail-closed before trusting any claim).
    const signingInput = `${headerB64}.${payloadB64}`;
    const signature = Buffer.from(sigB64, "base64url");

    if (header.alg === "RS256") {
      if (!header.kid) throw new JwtVerificationError("missing kid");
      const pem = await this.cfg.keyResolver(header.kid);
      const keyObject = createPublicKey(pem);
      const valid = cryptoVerify(
        "RSA-SHA256",
        Buffer.from(signingInput),
        keyObject,
        signature,
      );
      if (!valid) throw new JwtVerificationError("bad signature");
    } else if (header.alg === "HS256") {
      if (!this.cfg.hmacKeyResolver) {
        throw new JwtVerificationError("HS256 not configured");
      }
      const key = await this.cfg.hmacKeyResolver();
      const expected = createHmac("sha256", key).update(signingInput).digest();
      if (
        expected.length !== signature.length ||
        !timingSafeEqual(expected, signature)
      ) {
        throw new JwtVerificationError("bad signature");
      }
    } else {
      throw new JwtVerificationError(`unsupported alg ${header.alg}`);
    }

    const payload = decodeJson<JwtPayload>(payloadB64);
    const now = Date.parse(this.clock.nowIso());

    if (payload.iss !== this.cfg.issuer) {
      throw new JwtVerificationError("issuer mismatch");
    }
    if (!this.audienceMatches(payload.aud)) {
      throw new JwtVerificationError("audience mismatch");
    }
    if (payload.exp !== undefined && now > payload.exp * 1000 + this.skew) {
      throw new JwtVerificationError("token expired");
    }
    if (payload.nbf !== undefined && now < payload.nbf * 1000 - this.skew) {
      throw new JwtVerificationError("token not yet valid");
    }
    if (!payload.sub) throw new JwtVerificationError("missing subject");

    return { subject: payload.sub, scopes: this.scopes(payload) };
  }

  private audienceMatches(aud: string | string[] | undefined): boolean {
    if (aud === undefined) return false;
    const allowed = Array.isArray(this.cfg.audience)
      ? this.cfg.audience
      : [this.cfg.audience];
    const claim = Array.isArray(aud) ? aud : [aud];
    return claim.some((a) => allowed.includes(a));
  }

  private scopes(payload: JwtPayload): readonly string[] {
    if (payload.scp) return payload.scp.split(" ").filter(Boolean);
    if (payload.scope) return payload.scope.split(" ").filter(Boolean);
    if (payload.roles) return payload.roles;
    return [];
  }
}

function decodeJson<T>(b64url: string): T {
  try {
    return JSON.parse(Buffer.from(b64url, "base64url").toString("utf8")) as T;
  } catch {
    throw new JwtVerificationError("undecodable segment");
  }
}
