import crypto from 'node:crypto';

/**
 * LICK signing — KoreNet's per-agent HMAC-SHA256 request authentication
 * (X-Kore-LICK-Signature / -Timestamp / -Nonce). The signing key is sourced
 * from the environment ONLY (Key Vault / Workload Identity), never inline.
 *
 * Fail-closed: with no key, signing raises — it never fabricates a signature.
 */

const LICK_KEY_ENVS = ['KORE_LICK_HMAC_KEY', 'LICK_HMAC_KEY', 'KORENET_LICK_KEY', 'UNIVERSAL_LICK_HMAC_KEY'];

/**
 * Runtime-provisioned LICK key (e.g. minted for the signed-in user by the M365
 * credential broker). Held in memory ONLY and takes precedence over env keys.
 * The value is never logged or exposed; only its source name is surfaced.
 */
let runtimeKey: { key: string; source: string } | null = null;

/** Set (or clear) the runtime LICK key. Pass no key to clear it. */
export function setLickKey(key?: string, source = 'runtime'): void {
  runtimeKey = key ? { key, source } : null;
}

export interface LickSignature {
  signature: string; // hex HMAC-SHA256
  timestamp: string; // unix seconds
  nonce: string; // random hex
  keySource: string; // which env var provided the key (name only, never the value)
  algorithm: 'HMAC-SHA256';
  headers: Record<string, string>;
}

/** True if a LICK key is available (runtime-provisioned or in the environment). */
export function lickKeyAvailable(): { available: boolean; source?: string } {
  if (runtimeKey) return { available: true, source: runtimeKey.source };
  for (const name of LICK_KEY_ENVS) {
    if (process.env[name]) return { available: true, source: name };
  }
  return { available: false };
}

function resolveKey(): { key: string; source: string } {
  if (runtimeKey) return runtimeKey;
  for (const name of LICK_KEY_ENVS) {
    const v = process.env[name];
    if (v) return { key: v, source: name };
  }
  throw new Error(
    `LICK signing unavailable: no signing key provisioned or in the environment (checked ${LICK_KEY_ENVS.join(', ')}). ` +
      'Provide the LICK HMAC key via the M365 credential broker or Key Vault / Workload Identity. Fail-closed: no signature is produced.',
  );
}

/**
 * Produce a LICK signature over the canonical string
 * `${method}\n${path}\n${timestamp}\n${nonce}\n${bodySha256}` (the KoreNet
 * canonicalisation), returning the value and the three X-Kore-LICK-* headers.
 */
export function lickSign(input: {
  method?: string;
  path?: string;
  body?: string;
  agent?: string;
}): LickSignature {
  const { key, source } = resolveKey();
  const method = (input.method ?? 'POST').toUpperCase();
  const path = input.path ?? '/';
  const timestamp = Math.floor(Date.now() / 1000).toString();
  const nonce = crypto.randomBytes(16).toString('hex');
  const bodySha = crypto.createHash('sha256').update(input.body ?? '', 'utf8').digest('hex');
  const canonical = [method, path, timestamp, nonce, bodySha].join('\n');
  const signature = crypto.createHmac('sha256', key).update(canonical, 'utf8').digest('hex');

  const headers: Record<string, string> = {
    'X-Kore-LICK-Signature': signature,
    'X-Kore-LICK-Timestamp': timestamp,
    'X-Kore-LICK-Nonce': nonce,
  };
  if (input.agent) headers['X-Kore-LICK-Agent'] = input.agent;

  return { signature, timestamp, nonce, keySource: source, algorithm: 'HMAC-SHA256', headers };
}

/**
 * Verify a LICK signature (constant-time compare) against the same
 * canonicalisation — used to check inbound signatures.
 */
export function lickVerify(input: {
  method?: string;
  path?: string;
  body?: string;
  timestamp: string;
  nonce: string;
  signature: string;
}): boolean {
  const { key } = resolveKey();
  const canonical = [
    (input.method ?? 'POST').toUpperCase(),
    input.path ?? '/',
    input.timestamp,
    input.nonce,
    crypto.createHash('sha256').update(input.body ?? '', 'utf8').digest('hex'),
  ].join('\n');
  const expected = crypto.createHmac('sha256', key).update(canonical, 'utf8').digest('hex');
  const a = Buffer.from(expected, 'hex');
  const b = Buffer.from(input.signature, 'hex');
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}
