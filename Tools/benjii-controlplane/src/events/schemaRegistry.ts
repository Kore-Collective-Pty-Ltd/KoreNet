/**
 * Domain event schema registry — Zod schemas for the envelope + every payload.
 *
 * Publishers validate before sending; subscribers validate before acting. An
 * unknown or malformed event is rejected fail-closed (never acted upon). Adding
 * an `EventType` requires adding its payload schema here (governance seam).
 */

import { z } from "zod";

import { EventTypes, type EventType } from "../core/contracts/events";

const severity = z.enum(["LOW", "MEDIUM", "HIGH", "CRITICAL"]);
const actorRole = z.enum([
  "commander",
  "treasurer",
  "operator",
  "joint_operator",
  "agent",
  "system",
]);

const lickSeal = z.object({
  agentId: z.string().min(1),
  signature: z.string().min(1),
  timestamp: z.string().datetime(),
  nonce: z.string().min(1),
});

/** Per-event payload schemas. Every EventType MUST appear here. */
export const PayloadSchemas: Record<EventType, z.ZodTypeAny> = {
  [EventTypes.AgentTaskRequested]: z.object({
    capability: z.string(),
    domain: z.string(),
  }),
  [EventTypes.AgentTaskRouted]: z.object({
    agentId: z.string(),
    capability: z.string(),
  }),
  [EventTypes.AgentTaskCompleted]: z.object({
    agentId: z.string(),
    durationMs: z.number().nonnegative().optional(),
  }),
  [EventTypes.AgentErrorOccurred]: z.object({
    errorCode: z.string(),
    message: z.string(),
    category: z.enum([
      "payment",
      "settlement",
      "compliance",
      "infrastructure",
      "vault",
    ]),
    component: z.string(),
    retryable: z.boolean(),
    context: z.record(z.unknown()).optional(),
  }),
  [EventTypes.AgentStatusChecked]: z.object({
    agentId: z.string(),
    health: z.enum(["healthy", "degraded", "unavailable", "unknown"]),
  }),
  [EventTypes.FleetQueried]: z.object({ agentCount: z.number().int().nonnegative() }),
  [EventTypes.MemoryRetrievalExecuted]: z.object({
    layer: z.string(),
    hits: z.number().int().nonnegative(),
  }),
  [EventTypes.MemoryWriteRequested]: z.object({
    layer: z.string(),
    koreId: z.string(),
  }),
  [EventTypes.ApprovalRequested]: z.object({
    approvalId: z.string(),
    runbookId: z.string(),
  }),
  [EventTypes.ApprovalResolved]: z.object({
    approvalId: z.string(),
    approved: z.boolean(),
    resolver: z.string(),
  }),
  [EventTypes.SignedWriteRequested]: z.object({
    entity: z.string(),
    operation: z.string(),
  }),
  [EventTypes.SignedWriteCompleted]: z.object({
    entity: z.string(),
    id: z.string().optional(),
    ok: z.boolean(),
  }),
  [EventTypes.AuditRecordAppended]: z.object({
    action: z.string(),
    index: z.number().int().optional(),
  }),
  [EventTypes.WorkflowStateChanged]: z.object({
    from: z.string(),
    to: z.string(),
    event: z.string(),
  }),
  [EventTypes.CircuitBreakerTripped]: z.object({
    agentId: z.string(),
    state: z.enum(["open", "half-open", "closed"]),
  }),
};

/** Envelope schema; `payload` is refined per-type by {@link validateEnvelope}. */
export const EnvelopeSchema = z.object({
  id: z.string().min(1),
  type: z.string(),
  specVersion: z.literal("1.0"),
  source: z.string().min(1),
  correlationId: z.string().min(1),
  causationId: z.string().min(1).optional(),
  actorRole,
  occurredAt: z.string().datetime(),
  severity: severity.optional(),
  seal: lickSeal.optional(),
  payload: z.unknown(),
});

export interface ValidationResult {
  readonly ok: boolean;
  readonly errors: readonly string[];
}

/** Validate an unknown value as a well-formed, type-correct envelope. */
export function validateEnvelope(value: unknown): ValidationResult {
  const base = EnvelopeSchema.safeParse(value);
  if (!base.success) {
    return { ok: false, errors: base.error.issues.map((i) => i.message) };
  }
  const type = base.data.type as EventType;
  const payloadSchema = PayloadSchemas[type];
  if (!payloadSchema) {
    return { ok: false, errors: [`unknown event type: ${base.data.type}`] };
  }
  const payload = payloadSchema.safeParse(base.data.payload);
  if (!payload.success) {
    return {
      ok: false,
      errors: payload.error.issues.map((i) => `payload.${i.path.join(".")}: ${i.message}`),
    };
  }
  return { ok: true, errors: [] };
}
