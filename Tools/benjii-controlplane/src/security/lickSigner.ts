/**
 * LickSigner — HMAC-SHA256 LICK signing/verification for state-changing requests.
 *
 * The HMAC key is injected (sourced from Key Vault via the composition root),
 * NEVER inlined. Verification enforces freshness (timestamp skew) + replay
 * protection is delegated to the caller's nonce store.
 */

import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

import type { ErrorCategory, LickSeal } from "../core/contracts/events";
import type { Clock, LickSignerPort } from "../core/ports";

export interface LickSignerConfig {
  /** Max allowed clock skew for a signature timestamp, ms. */
  readonly maxSkewMs?: number;
  /** Resolves the per-agent HMAC key (Key Vault ref -> bytes). */
  readonly keyResolver: (agentId: string) => Promise<Buffer>;
  readonly nonceFactory?: () => string;
}

export class LickSigner implements LickSignerPort {
  private readonly maxSkewMs: number;

  constructor(
    private readonly clock: Clock,
    private readonly cfg: LickSignerConfig,
  ) {
    this.maxSkewMs = cfg.maxSkewMs ?? 300_000;
  }

  async sign(
    agentId: string,
    body: string,
    _category: ErrorCategory | "generic",
  ): Promise<LickSeal> {
    const key = await this.cfg.keyResolver(agentId);
    const timestamp = this.clock.nowIso();
    const nonce = this.cfg.nonceFactory
      ? this.cfg.nonceFactory()
      : cryptoRandom();
    const signature = this.hmac(key, this.canonical(body, timestamp, nonce));
    return { agentId, signature, timestamp, nonce };
  }

  async verify(body: string, seal: LickSeal): Promise<boolean> {
    // Freshness gate (fail-closed on stale/malformed timestamps).
    const ts = Date.parse(seal.timestamp);
    if (Number.isNaN(ts)) return false;
    const now = Date.parse(this.clock.nowIso());
    if (Math.abs(now - ts) > this.maxSkewMs) return false;

    const key = await this.cfg.keyResolver(seal.agentId);
    const expected = this.hmac(
      key,
      this.canonical(body, seal.timestamp, seal.nonce),
    );
    return safeEqualHex(expected, seal.signature);
  }

  private canonical(body: string, timestamp: string, nonce: string): string {
    return `${timestamp}\n${nonce}\n${body}`;
  }

  private hmac(key: Buffer, data: string): string {
    return createHmac("sha256", key).update(data, "utf8").digest("hex");
  }
}

function cryptoRandom(): string {
  // cryptographically unique per seal: 128 bits of CSPRNG entropy so
  // concurrent dispatches can never collide in a server replay cache
  return randomBytes(16).toString("hex");
}

function safeEqualHex(a: string, b: string): boolean {
  const ba = Buffer.from(a, "hex");
  const bb = Buffer.from(b, "hex");
  if (ba.length !== bb.length || ba.length === 0) return false;
  return timingSafeEqual(ba, bb);
}
