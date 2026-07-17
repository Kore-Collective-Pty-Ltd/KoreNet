import { generateKeyPairSync, randomBytes } from 'node:crypto';
import {
  canonicalize,
  signingBase,
  skewSeconds,
  assertWithinSkew,
  hmacSignHex,
  hmacVerifyHex,
  edSignBase64,
  edVerifyBase64,
  NonceCache,
} from './crypto-core';

describe('canonicalize', () => {
  it('sorts object keys recursively so ordering does not change output', () => {
    expect(canonicalize({ b: 1, a: 2 })).toBe(canonicalize({ a: 2, b: 1 }));
    expect(canonicalize({ z: { y: 1, x: 2 }, a: 3 })).toBe('{"a":3,"z":{"x":2,"y":1}}');
  });

  it('preserves array order (arrays are ordered)', () => {
    expect(canonicalize([3, 1, 2])).toBe('[3,1,2]');
  });

  it('handles primitives and null', () => {
    expect(canonicalize('x')).toBe('"x"');
    expect(canonicalize(42)).toBe('42');
    expect(canonicalize(null)).toBe('null');
  });

  it('throws on circular references', () => {
    const a: Record<string, unknown> = {};
    a.self = a;
    expect(() => canonicalize(a)).toThrow(/circular/i);
  });
});

describe('signingBase', () => {
  it('binds timestamp, nonce and payload deterministically', () => {
    expect(signingBase('{"a":1}', '2026-07-17T00:00:00Z', 'n1')).toBe('2026-07-17T00:00:00Z.n1.{"a":1}');
  });
});

describe('skew', () => {
  const now = Date.parse('2026-07-17T00:00:00Z');

  it('computes absolute skew in seconds', () => {
    expect(skewSeconds('2026-07-17T00:00:30Z', now)).toBe(30);
    expect(skewSeconds('2026-07-16T23:59:30Z', now)).toBe(30);
  });

  it('throws on a non-ISO timestamp', () => {
    expect(() => skewSeconds('not-a-date', now)).toThrow(/ISO-8601/);
  });

  it('assertWithinSkew passes inside the window and throws outside it', () => {
    expect(() => assertWithinSkew('2026-07-17T00:04:00Z', 300, now)).not.toThrow();
    expect(() => assertWithinSkew('2026-07-17T00:06:00Z', 300, now)).toThrow(/anti-replay/);
  });
});

describe('HMAC (LICK)', () => {
  const key = Buffer.from('dev-lick-key-0123456789abcdef');
  const base = signingBase(canonicalize({ a: 1 }), '2026-07-17T00:00:00Z', 'n1');

  it('sign then verify round-trips', () => {
    const sig = hmacSignHex(key, base);
    expect(sig).toMatch(/^[0-9a-f]{64}$/);
    expect(hmacVerifyHex(key, base, sig)).toBe(true);
  });

  it('rejects a tampered payload', () => {
    const sig = hmacSignHex(key, base);
    expect(hmacVerifyHex(key, base + 'x', sig)).toBe(false);
  });

  it('rejects a wrong key', () => {
    const sig = hmacSignHex(key, base);
    expect(hmacVerifyHex(Buffer.from('other-key-9999999999999999'), base, sig)).toBe(false);
  });

  it('returns false (never throws) on malformed signature hex', () => {
    expect(hmacVerifyHex(key, base, 'zzzz')).toBe(false);
    expect(hmacVerifyHex(key, base, '')).toBe(false);
  });
});

describe('Ed25519 hybrid', () => {
  const { publicKey, privateKey } = generateKeyPairSync('ed25519');
  const base = signingBase(canonicalize({ b: 2, a: 1 }), '2026-07-17T00:00:00Z', 'n2');

  it('sign then verify round-trips', () => {
    const sig = edSignBase64(privateKey, base);
    expect(edVerifyBase64(publicKey, base, sig)).toBe(true);
  });

  it('rejects a tampered payload', () => {
    const sig = edSignBase64(privateKey, base);
    expect(edVerifyBase64(publicKey, base + 'x', sig)).toBe(false);
  });

  it('rejects a signature from a different key', () => {
    const other = generateKeyPairSync('ed25519');
    const sig = edSignBase64(other.privateKey, base);
    expect(edVerifyBase64(publicKey, base, sig)).toBe(false);
  });

  it('returns false (never throws) on malformed base64', () => {
    expect(edVerifyBase64(publicKey, base, '!!!not-base64!!!')).toBe(false);
  });
});

describe('NonceCache (anti-replay)', () => {
  it('accepts a fresh nonce once and rejects a replay', () => {
    const cache = new NonceCache(1000, 300_000);
    const n = randomBytes(8).toString('hex');
    expect(cache.remember(n)).toBe(true);
    expect(cache.remember(n)).toBe(false);
  });

  it('treats distinct nonces independently', () => {
    const cache = new NonceCache(1000, 300_000);
    expect(cache.remember('a')).toBe(true);
    expect(cache.remember('b')).toBe(true);
    expect(cache.size).toBe(2);
  });

  it('evicts entries older than the TTL when over capacity', () => {
    const cache = new NonceCache(1, 1000);
    const t0 = 1_000_000;
    expect(cache.remember('old', t0)).toBe(true);
    // Far in the future and over capacity -> the stale entry is evicted.
    expect(cache.remember('new', t0 + 10_000)).toBe(true);
    // 'old' was evicted, so it is treated as fresh again.
    expect(cache.remember('old', t0 + 10_000)).toBe(true);
  });
});
