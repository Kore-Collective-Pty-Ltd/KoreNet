/**
 * Memory layers — makes the four VectorMesh memory layers first-class
 * (episodic / semantic / operational / evidence, enhancements 12-15). Each layer
 * has documented semantics (retention + sensitivity); `LayeredMemoryStore` is a
 * thin facade over `MemoryPort` that scopes recall/remember to a single layer and
 * enforces the signed-write contract on `remember`.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import type { LickSeal } from "../../core/contracts/events";
import type { MemoryLayer, MemoryPort, MemoryRecord } from "../../core/ports";

export interface LayerSpec {
  readonly layer: MemoryLayer;
  readonly description: string;
  readonly sensitivity: "low" | "medium" | "high";
  readonly defaultRetentionDays: number;
}

export const MEMORY_LAYERS: Record<MemoryLayer, LayerSpec> = {
  episodic: {
    layer: "episodic",
    description: "Time-ordered events / interactions (what happened, when).",
    sensitivity: "medium",
    defaultRetentionDays: 90,
  },
  semantic: {
    layer: "semantic",
    description: "Distilled concepts / facts (what is true).",
    sensitivity: "low",
    defaultRetentionDays: 365,
  },
  operational: {
    layer: "operational",
    description: "Runbooks / procedures / operational state (how to act).",
    sensitivity: "medium",
    defaultRetentionDays: 180,
  },
  evidence: {
    layer: "evidence",
    description: "Audit / compliance evidence (provable records).",
    sensitivity: "high",
    defaultRetentionDays: 2555, // ~7y regulatory retention
  },
};

export class LayeredMemoryStore {
  constructor(private readonly memory: MemoryPort) {}

  /** Recall from a single layer (read-only, correlation-carrying). */
  async recall(
    ctx: CorrelationContext,
    layer: MemoryLayer,
    text: string,
    topK = 8,
    metadataFilter?: Record<string, string>,
  ): Promise<readonly MemoryRecord[]> {
    return this.memory.retrieve(ctx, {
      text,
      layers: [layer],
      topK,
      ...(ctx.tenantId ? { tenantId: ctx.tenantId } : {}),
      ...(metadataFilter ? { metadataFilter } : {}),
    });
  }

  /** Persist to a single layer — requires a LICK seal (signed write). */
  async remember(
    ctx: CorrelationContext,
    layer: MemoryLayer,
    text: string,
    metadata: Record<string, string>,
    koreId: string,
    seal: LickSeal,
  ): Promise<{ ok: boolean; id?: string }> {
    return this.memory.writeSigned(
      ctx,
      { layer, text, metadata, koreId },
      seal,
    );
  }
}
