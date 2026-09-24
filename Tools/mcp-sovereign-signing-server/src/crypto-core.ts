/**
 * Pure, dependency-injected crypto/canonicalization primitives for the
 * Sovereign Signing server. Extracted from index.ts so they can be unit-tested
 * in isolation (no server bootstrap, no Key Vault, no network). index.ts is the
 * only production consumer — there is no duplicate implementation.
 *
 * All functions are deterministic and side-effect free except NonceCache, whose
 * only state is an in-memory replay-rejection map.
 */

import { createHmac, timingSafeEqual, sign as edSignRaw, verify as edVerifyRaw } from 'node:crypto';
import type { KeyObject } from 'node:crypto';

/**
 * Deterministic JSON: object keys sorted recursively so signer and verifier
 * always hash byte-identical input regardless of key ordering. Throws on
 * circular references.
 */
export function canonicalize(value: unknown): string {
  const seen = new WeakSet<object>();
  const walk = (v: unknown): unknown => {
    if (v === null || typeof v !== 'object') return v;
    if (seen.has(v as object)) throw new Error('Cannot canonicalize a value with circular references');
    seen.add(v as object);
    if (Array.isArray(v)) return v.map(walk);
    const out: Record<string, unknown> = {};
    for (const k of Object.keys(v as Record<string, unknown>).sort()) out[k] = walk((v as Record<string, unknown>)[k]);
    return out;
  };
  return JSON.stringify(walk(value));
}

/** Binds payload + timestamp + nonce so a signature cannot be replayed with a
 * different time/nonce. */
export function signingBase(canonicalPayload: string, timestamp: string, nonce: string): string {
  return `${timestamp}.${nonce}.${canonicalPayload}`;
}

/** Absolute clock skew in seconds. Throws on a non-ISO-8601 timestamp. */
export function skewSeconds(timestamp: string, now: number = Date.now()): number {
  const t = Date.parse(timestamp);
  if (Number.isNaN(t)) throw new Error(`Invalid timestamp '${timestamp}' — must be ISO-8601`);
  return Math.abs(now - t) / 1000;
}

/** Throws if the timestamp is outside the allowed anti-replay window. */
export function assertWithinSkew(timestamp: string, maxSkewSeconds: number, now: number = Date.now()): void {
  const skew = skewSeconds(timestamp, now);
  if (skew > maxSkewSeconds) {
    throw new Error(`Timestamp skew ${Math.round(skew)}s exceeds max ${maxSkewSeconds}s (anti-replay)`);
  }
}

/** LICK HMAC-SHA256 signature (hex) over the signing base with the given key. */
export function hmacSignHex(key: Buffer, base: string): string {
  return createHmac('sha256', key).update(base, 'utf8').digest('hex');
}

/** Constant-time HMAC verification. Never throws — returns false on any malformed input. */
export function hmacVerifyHex(key: Buffer, base: string, sigHex: string): boolean {
  const expected = Buffer.from(hmacSignHex(key, base), 'hex');
  let provided: Buffer;
  try {
    provided = Buffer.from(sigHex, 'hex');
  } catch {
    return false;
  }
  if (expected.length !== provided.length) return false;
  return timingSafeEqual(expected, provided);
}

/** Ed25519 (EdDSA) signature, base64-encoded, over the signing base. */
export function edSignBase64(privateKey: KeyObject, base: string): string {
  return edSignRaw(null, Buffer.from(base, 'utf8'), privateKey).toString('base64');
}

/** Ed25519 verification. Never throws — returns false on malformed signatures. */
export function edVerifyBase64(publicKey: KeyObject, base: string, sigB64: string): boolean {
  try {
    return edVerifyRaw(null, Buffer.from(base, 'utf8'), publicKey, Buffer.from(sigB64, 'base64'));
  } catch {
    return false;
  }
}

/**
 * Bounded in-process nonce replay-rejection cache. A distributed deployment
 * should front this with Redis; in-process protection is still enforced here
 * (best-effort, never fails open).
 */
export class NonceCache {
  private readonly cache = new Map<string, number>();

  constructor(
    private readonly maxSize: number,
    private readonly ttlMs: number,
  ) {}

  /** Returns true if the nonce is fresh (and records it); false if already seen. */
  remember(nonce: string, now: number = Date.now()): boolean {
    if (this.cache.size > this.maxSize) {
      for (const [k, ts] of this.cache) {
        if (now - ts > this.ttlMs) this.cache.delete(k);
        if (this.cache.size <= this.maxSize) break;
      }
    }
    if (this.cache.has(nonce)) return false;
    this.cache.set(nonce, now);
    return true;
  }

  get size(): number {
    return this.cache.size;
  }
}
