/** Factory helpers for correlation contexts + event envelopes. */

import { randomUUID } from "node:crypto";

import type { Clock } from "../ports";
import type { ActorRole, CommanderContext, CorrelationContext } from "./correlation";
import type {
  EventEnvelope,
  EventType,
  LickSeal,
  Severity,
} from "./events";

export interface NewContextInput {
  readonly actorRole: ActorRole;
  readonly correlationId?: string;
  readonly causationId?: string;
  readonly commanderContext?: CommanderContext;
  readonly subject?: string;
  readonly tenantId?: string;
}

export function newCorrelationContext(
  clock: Clock,
  input: NewContextInput,
): CorrelationContext {
  return {
    correlationId: input.correlationId ?? randomUUID(),
    ...(input.causationId ? { causationId: input.causationId } : {}),
    actorRole: input.actorRole,
    ...(input.commanderContext ? { commanderContext: input.commanderContext } : {}),
    ...(input.subject ? { subject: input.subject } : {}),
    ...(input.tenantId ? { tenantId: input.tenantId } : {}),
    initiatedAt: clock.nowIso(),
  };
}

/** Derive a child context for a caused message (propagates causationId). */
export function childContext(
  parent: CorrelationContext,
  clock: Clock,
): CorrelationContext {
  return {
    ...parent,
    causationId: parent.correlationId,
    initiatedAt: clock.nowIso(),
  };
}

export interface NewEnvelopeInput<T> {
  readonly type: EventType;
  readonly source: string;
  readonly payload: T;
  readonly severity?: Severity;
  readonly seal?: LickSeal;
}

export function newEnvelope<T>(
  ctx: CorrelationContext,
  clock: Clock,
  input: NewEnvelopeInput<T>,
): EventEnvelope<T> {
  return {
    id: randomUUID(),
    type: input.type,
    specVersion: "1.0",
    source: input.source,
    correlationId: ctx.correlationId,
    ...(ctx.causationId ? { causationId: ctx.causationId } : {}),
    actorRole: ctx.actorRole,
    occurredAt: clock.nowIso(),
    ...(input.severity ? { severity: input.severity } : {}),
    ...(input.seal ? { seal: input.seal } : {}),
    payload: input.payload,
  };
}
