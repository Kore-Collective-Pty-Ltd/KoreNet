import crypto from 'node:crypto';

import { lickSign, lickVerify, lickKeyAvailable, LickSignature } from './lick.js';

/**
 * LICK-signed SQGA envelopes.
 *
 * Every "above" feature (M365 sign-in, credential provisioning, settings/config
 * changes, CRM + memory writes) can wrap its event in a signed, verifiable
 * envelope on the Sovereign Quantum Global Audit (SQGA) plane. Each envelope
 * carries the event, a SHA-256 of its canonical payload, and a LICK-HMAC
 * signature over that canonical form, so it can be independently verified.
 *
 * Fail-closed: when no LICK key is provisioned the envelope is still produced for
 * the local record but marked `signed:false` with a reason — it is NOT treated as
 * authoritative (mirrors SQGA doctrine: an unauditable act is not authoritative).
 */

export interface SqgaEnvelope {
  schemaVersion: '1.0.0';
  plane: 'SQGA';
  fabric: 'nexus-quantum-sovereign-mesh-fabric';
  eventType: string;
  correlationId: string;
  actor: string;
  ts: string; // ISO-8601 UTC
  payload: unknown;
  payloadSha256: string;
  signed: boolean;
  lick: LickSignature | null;
  reason?: string; // populated when signed=false (fail-closed)
}

/** The exact canonical string a LICK signature covers for an envelope. */
function envelopeCanonical(e: {
  eventType: string;
  correlationId: string;
  actor: string;
  ts: string;
  payloadSha256: string;
}): string {
  return JSON.stringify({
    plane: 'SQGA',
    eventType: e.eventType,
    correlationId: e.correlationId,
    actor: e.actor,
    ts: e.ts,
    payloadSha256: e.payloadSha256,
  });
}

function sha256(s: string): string {
  return crypto.createHash('sha256').update(s, 'utf8').digest('hex');
}

/**
 * Generate a LICK-signed SQGA envelope for an event. `payload` MUST be
 * JSON-serialisable and MUST NOT contain secrets (only booleans / non-secret
 * identifiers) — the envelope is an audit record, not a credential carrier.
 */
export function generateEnvelope(
  eventType: string,
  payload: unknown,
  opts: { correlationId?: string; actor?: string } = {},
): SqgaEnvelope {
  const correlationId = opts.correlationId || crypto.randomUUID();
  const actor = opts.actor || 'benjii-prime';
  const ts = new Date().toISOString();
  const payloadSha256 = sha256(JSON.stringify(payload ?? null));

  const base: Omit<SqgaEnvelope, 'signed' | 'lick' | 'reason'> = {
    schemaVersion: '1.0.0',
    plane: 'SQGA',
    fabric: 'nexus-quantum-sovereign-mesh-fabric',
    eventType,
    correlationId,
    actor,
    ts,
    payload,
    payloadSha256,
  };

  const avail = lickKeyAvailable();
  if (!avail.available) {
    return {
      ...base,
      signed: false,
      lick: null,
      reason: 'LICK key unavailable (fail-closed): envelope recorded but NOT authoritative.',
    };
  }
  try {
    const lick = lickSign({
      method: 'ENVELOPE',
      path: `/sqga/${eventType}`,
      body: envelopeCanonical({ eventType, correlationId, actor, ts, payloadSha256 }),
      agent: actor,
    });
    return { ...base, signed: true, lick };
  } catch (err) {
    return {
      ...base,
      signed: false,
      lick: null,
      reason: `LICK signing failed (fail-closed): ${err instanceof Error ? err.message : String(err)}`,
    };
  }
}

export interface EnvelopeVerification {
  valid: boolean;
  checks: {
    hasSignature: boolean;
    payloadIntegrity: boolean; // recomputed payloadSha256 matches
    signatureValid: boolean; // LICK HMAC verifies
  };
  reason?: string;
}

/**
 * Verify a LICK-signed SQGA envelope: recompute the payload digest and verify the
 * LICK signature over the canonical form. Fail-closed on any missing part.
 */
export function verifyEnvelope(env: SqgaEnvelope): EnvelopeVerification {
  const checks = { hasSignature: false, payloadIntegrity: false, signatureValid: false };

  if (!env || env.plane !== 'SQGA' || !env.lick || !env.signed) {
    return { valid: false, checks, reason: 'envelope is unsigned or malformed (fail-closed)' };
  }
  checks.hasSignature = true;

  const recomputed = sha256(JSON.stringify(env.payload ?? null));
  checks.payloadIntegrity = recomputed === env.payloadSha256;
  if (!checks.payloadIntegrity) {
    return { valid: false, checks, reason: 'payload digest mismatch — envelope was tampered' };
  }

  try {
    checks.signatureValid = lickVerify({
      method: 'ENVELOPE',
      path: `/sqga/${env.eventType}`,
      body: envelopeCanonical({
        eventType: env.eventType,
        correlationId: env.correlationId,
        actor: env.actor,
        ts: env.ts,
        payloadSha256: env.payloadSha256,
      }),
      timestamp: env.lick.timestamp,
      nonce: env.lick.nonce,
      signature: env.lick.signature,
    });
  } catch (err) {
    return { valid: false, checks, reason: err instanceof Error ? err.message : String(err) };
  }

  return {
    valid: checks.hasSignature && checks.payloadIntegrity && checks.signatureValid,
    checks,
    reason: checks.signatureValid ? undefined : 'LICK signature did not verify',
  };
}
