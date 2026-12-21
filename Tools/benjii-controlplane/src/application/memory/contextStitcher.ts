/**
 * ContextStitcher — merges multiple memory result sets (e.g. one per VectorMesh
 * node / layer) into a single ranked list. Uses score normalisation (min-max
 * per set) + Reciprocal Rank Fusion (RRF) so heterogeneous scoring scales are
 * comparable, then de-duplicates by record id keeping the best-fused rank.
 */

import type { MemoryRecord } from "../../core/ports";

export interface StitchOptions {
  /** RRF constant; larger = flatter fusion. Default 60 (common choice). */
  readonly k?: number;
  readonly topK?: number;
}

export class ContextStitcher {
  stitch(
    resultSets: readonly (readonly MemoryRecord[])[],
    opts: StitchOptions = {},
  ): MemoryRecord[] {
    const k = opts.k ?? 60;
    const fused = new Map<string, { record: MemoryRecord; score: number }>();

    for (const set of resultSets) {
      const normalized = this.normalize(set);
      normalized.forEach((record, rank) => {
        // RRF contribution + a small normalized-score tie-breaker.
        const contribution = 1 / (k + rank + 1) + record.score * 1e-3;
        const existing = fused.get(record.id);
        if (existing) {
          existing.score += contribution;
        } else {
          fused.set(record.id, { record, score: contribution });
        }
      });
    }

    const ranked = [...fused.values()]
      .sort((a, b) => b.score - a.score)
      .map((f) => f.record);
    return opts.topK ? ranked.slice(0, opts.topK) : ranked;
  }

  /** Min-max normalise scores within a set (stable order preserved). */
  private normalize(set: readonly MemoryRecord[]): MemoryRecord[] {
    if (set.length === 0) return [];
    const scores = set.map((r) => r.score);
    const min = Math.min(...scores);
    const max = Math.max(...scores);
    const range = max - min;
    const sorted = [...set].sort((a, b) => b.score - a.score);
    return sorted.map((r) => ({
      ...r,
      score: range === 0 ? 1 : (r.score - min) / range,
    }));
  }
}
