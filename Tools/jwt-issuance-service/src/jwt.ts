/**
 * RS256 JWT signing.
 *
 * Keys are NEVER hardcoded. The PEM private key is provided via the environment
 * (JWT_PRIVATE_KEY_PEM), which in production is mounted from Azure Key Vault via
 * the Workload Identity + Secret Provider CSI driver — see README "Integration".
 *
 * Only asymmetric RS256 is supported; unsigned (alg: none) tokens are impossible
 * by construction because `jose` requires a key for SignJWT.
 */

import { SignJWT, importPKCS8, importSPKI, exportJWK, type KeyLike, type JWK } from "jose";
import { createPublicKey } from "crypto";
import { v4 as uuidv4 } from "uuid";
import { type Role, permissionsForRole } from "./roles";

const ALG = "RS256";

export interface IssueTokenInput {
  /** The subject — the authenticated principal the token represents. */
  subject: string;
  /** Role driving the permission scope. */
  role: Role;
  /** Token lifetime in seconds. */
  expiresInSeconds: number;
  /** Allowlisted audience for the target KoreNet service. */
  audience?: "korenet-agents" | "korenet-fleet";
}

export interface KoreNetClaims {
  sub: string;
  role: Role;
  permissions: readonly string[];
  authority: "Bryan";
  iss: string;
  aud: string;
  jti: string;
}

let cachedKey: KeyLike | null = null;

async function getPrivateKey(): Promise<KeyLike> {
  if (cachedKey) {
    return cachedKey;
  }
  const pem = process.env.JWT_PRIVATE_KEY_PEM;
  if (!pem || pem.trim().length === 0) {
    // Fail explicitly — never fall back to an unsigned or weak path.
    throw new Error("JWT_PRIVATE_KEY_PEM is not set; cannot sign tokens (RS256 private key required)");
  }
  cachedKey = await importPKCS8(pem, ALG);
  return cachedKey;
}

export interface IssuedToken {
  token: string;
  jti: string;
  expiresAt: string;
  claims: KoreNetClaims;
}

export async function issueToken(input: IssueTokenInput): Promise<IssuedToken> {
  const key = await getPrivateKey();

  const issuer = process.env.JWT_ISSUER ?? "https://auth.korenet.cloud";
  const audience = input.audience ?? process.env.JWT_AUDIENCE ?? "korenet-agents";
  const keyId = process.env.JWT_KEY_ID ?? "korenet-jwt-rs256";

  const jti = uuidv4();
  const nowSeconds = Math.floor(Date.now() / 1000);
  const expSeconds = nowSeconds + input.expiresInSeconds;

  const permissions = permissionsForRole(input.role);

  const token = await new SignJWT({
    role: input.role,
    permissions,
    // Every KoreNet token records the orchestration authority explicitly.
    authority: "Bryan",
  })
    .setProtectedHeader({ alg: ALG, kid: keyId, typ: "JWT" })
    .setSubject(input.subject)
    .setIssuer(issuer)
    .setAudience(audience)
    .setJti(jti)
    .setIssuedAt(nowSeconds)
    .setExpirationTime(expSeconds)
    .sign(key);

  const claims: KoreNetClaims = {
    sub: input.subject,
    role: input.role,
    permissions,
    authority: "Bryan",
    iss: issuer,
    aud: audience,
    jti,
  };

  return {
    token,
    jti,
    expiresAt: new Date(expSeconds * 1000).toISOString(),
    claims,
  };
}

let cachedJwks: { keys: JWK[] } | null = null;

/**
 * Public JWKS for ecosystem-wide token verification.
 *
 * Derived from the configured private key (or an explicit public key via
 * JWT_PUBLIC_KEY_PEM). Consumers fetch this at `${JWT_ISSUER}/.well-known/jwks.json`
 * and verify RS256 signatures without ever holding the private key.
 */
export async function getJwks(): Promise<{ keys: JWK[] }> {
  if (cachedJwks) {
    return cachedJwks;
  }
  const keyId = process.env.JWT_KEY_ID ?? "korenet-jwt-rs256";

  let publicKeyLike: KeyLike;
  const publicPem = process.env.JWT_PUBLIC_KEY_PEM;
  if (publicPem && publicPem.trim().length > 0) {
    publicKeyLike = await importSPKI(publicPem, ALG);
  } else {
    const privatePem = process.env.JWT_PRIVATE_KEY_PEM;
    if (!privatePem || privatePem.trim().length === 0) {
      throw new Error("No key material available to build JWKS (set JWT_PUBLIC_KEY_PEM or JWT_PRIVATE_KEY_PEM)");
    }
    // Derive the public key from the private key without exposing private material.
    const spki = createPublicKey({ key: privatePem, format: "pem" })
      .export({ type: "spki", format: "pem" })
      .toString();
    publicKeyLike = await importSPKI(spki, ALG);
  }

  const jwk = await exportJWK(publicKeyLike);
  jwk.kid = keyId;
  jwk.alg = ALG;
  jwk.use = "sig";
  cachedJwks = { keys: [jwk] };
  return cachedJwks;
}
