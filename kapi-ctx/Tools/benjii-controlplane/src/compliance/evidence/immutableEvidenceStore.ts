/**
 * ImmutableEvidenceStoreAdapter (compliance) — WORM (write-once-read-many)
 * evidence store with a tamper-evident hash chain.
 *
 * Each appended record links to the previous record's hash, so any mutation or
 * deletion breaks the chain and is detectable by {@link verifyChain}. The
 * physical backend (e.g. Azure immutable blob with a legal-hold policy) is
 * injected via {@link WormBackendPort} — this adapter owns the chain + signing
 * contract, not the storage medium.
 *
 * Fail-closed:
 *  - An unsigned append is rejected (EVIDENCE_UNSIGNED).
 *  - A verification with a broken link returns { valid: false } with the id.
 */

import { createHash } from "node:crypto";

import type { CorrelationContext } from "../../core/contracts/correlation";
import { GovernanceViolation } from "../../core/contracts/errors";
import type { LickSeal } from "../../core/contracts/events";

export interface EvidenceRecord {
  readonly id: string;
  readonly kind: string;
  readonly correlationId: string;
  readonly payload: unknown;
  readonly prevHash: string;
  readonly hash: string;
  readonly seal: LickSeal;
  readonly at: string;
}

/** Append-only physical backend. Implementations MUST NOT update or delete. */
export interface WormBackendPort {
  append(record: EvidenceRecord): Promise<void>;
  /** Hash of the current chain head, or the genesis marker when empty. */
  head(): Promise<string>;
  /** Ordered records for chain verification. */
  list(): Promise<readonly EvidenceRecord[]>;
}

export const GENESIS_HASH = "0".repeat(64);

/** Deterministic in-memory backend for tests + local development. */
export class InMemoryWormBackend implements WormBackendPort {
  private readonly records: EvidenceRecord[] = [];
  async append(record: EvidenceRecord): Promise<void> {
    this.records.push(record);
  }
  async head(): Promise<string> {
    return this.records.at(-1)?.hash ?? GENESIS_HASH;
  }
  async list(): Promise<readonly EvidenceRecord[]> {
    return [...this.records];
  }
}

export class ImmutableEvidenceStoreAdapter {
  constructor(
    private readonly backend: WormBackendPort,
    private readonly clock: { nowIso(): string },
  ) {}

  private static computeHash(
    correlationId: string,
    kind: string,
    payload: unknown,
    prevHash: string,
  ): string {
    const body = JSON.stringify({ correlationId, kind, payload, prevHash });
    return createHash("sha256").update(body).digest("hex");
  }

  async append(
    ctx: CorrelationContext,
    kind: string,
    payload: unknown,
    seal: LickSeal,
  ): Promise<EvidenceRecord> {
    if (!seal?.signature) {
      // Fail-closed: unsigned evidence is not evidence.
      throw new GovernanceViolation("EVIDENCE_UNSIGNED", ctx.correlationId, {
        kind,
      });
    }
    const prevHash = await this.backend.head();
    const hash = ImmutableEvidenceStoreAdapter.computeHash(
      ctx.correlationId,
      kind,
      payload,
      prevHash,
    );
    const record: EvidenceRecord = {
      id: hash.slice(0, 32),
      kind,
      correlationId: ctx.correlationId,
      payload,
      prevHash,
      hash,
      seal,
      at: this.clock.nowIso(),
    };
    await this.backend.append(record); // WORM: append-only.
    return record;
  }

  /** Recompute the chain and confirm every link + hash is intact. */
  async verifyChain(): Promise<{ valid: boolean; brokenAt?: string }> {
    const records = await this.backend.list();
    let prevHash = GENESIS_HASH;
    for (const r of records) {
      if (r.prevHash !== prevHash) return { valid: false, brokenAt: r.id };
      const expected = ImmutableEvidenceStoreAdapter.computeHash(
        r.correlationId,
        r.kind,
        r.payload,
        r.prevHash,
      );
      if (expected !== r.hash) return { valid: false, brokenAt: r.id };
      prevHash = r.hash;
    }
    return { valid: true };
  }
}
