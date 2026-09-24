/**
 * RetrievalPolicy — memory retrieval policy engine + role-aware context filter.
 *
 *  - `scopeQuery`: injects the caller's tenant, caps `topK` by role, and removes
 *    restricted layers (e.g. `evidence` is commander/treasurer only). Least-
 *    context by default.
 *  - `filterRecords`: drops any record that leaks across the caller's tenant or
 *    exposes a restricted layer (defence-in-depth: enforced on the way out too).
 */

import type { ActorRole, CorrelationContext } from "../../core/contracts/correlation";
import type { MemoryLayer, MemoryQuery, MemoryRecord } from "../../core/ports";

const ROLE_TOPK: Record<ActorRole, number> = {
  operator: 8,
  joint_operator: 8,
  agent: 8,
  treasurer: 16,
  system: 16,
  commander: 64,
};

/** Layers a role may read. `evidence` is restricted to oversight roles. */
const ROLE_LAYERS: Record<ActorRole, readonly MemoryLayer[]> = {
  operator: ["episodic", "semantic", "operational"],
  joint_operator: ["episodic", "semantic", "operational"],
  agent: ["semantic", "operational"],
  treasurer: ["episodic", "semantic", "operational", "evidence"],
  system: ["episodic", "semantic", "operational", "evidence"],
  commander: ["episodic", "semantic", "operational", "evidence"],
};

export class RetrievalPolicy {
  scopeQuery(ctx: CorrelationContext, query: MemoryQuery): MemoryQuery {
    const allowedLayers = ROLE_LAYERS[ctx.actorRole];
    const layers = query.layers.filter((l) => allowedLayers.includes(l));
    const cap = ROLE_TOPK[ctx.actorRole];
    return {
      ...query,
      layers: layers.length > 0 ? layers : (allowedLayers.slice(0, 1) as MemoryLayer[]),
      topK: Math.min(query.topK, cap),
      ...(ctx.tenantId ? { tenantId: ctx.tenantId } : {}),
    };
  }

  filterRecords(
    ctx: CorrelationContext,
    records: readonly MemoryRecord[],
  ): MemoryRecord[] {
    const allowedLayers = ROLE_LAYERS[ctx.actorRole];
    return records.filter((r) => {
      if (!allowedLayers.includes(r.layer)) return false;
      // Tenant isolation: a record tagged with a different tenant is dropped.
      const recTenant = r.metadata["tenantId"];
      if (ctx.tenantId && recTenant && recTenant !== ctx.tenantId) return false;
      return true;
    });
  }
}
