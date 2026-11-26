/**
 * Canonical event envelope + domain event type registry for the control plane.
 *
 * Every event that crosses EventBus / Event Grid / Event Hub is wrapped in
 * `EventEnvelope<T>`. Envelopes are immutable, correlation-stamped, and (for
 * state-changing events) LICK-signable. Consumers validate against the schema
 * registry (see `src/events/schemaRegistry.ts`) before acting.
 */

import type { ActorRole } from "./correlation";

/** Severity for error / audit events. */
export type Severity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

/**
 * The closed set of first-class domain event types. Adding a type here is a
 * governance decision (it must also get a Zod schema in the schema registry).
 */
export const EventTypes = {
  AgentTaskRequested: "agent.task.requested",
  AgentTaskRouted: "agent.task.routed",
  AgentTaskCompleted: "agent.task.completed",
  AgentErrorOccurred: "agent.error.occurred",
  AgentStatusChecked: "agent.status.checked",
  FleetQueried: "fleet.queried",
  MemoryRetrievalExecuted: "memory.retrieval.executed",
  MemoryWriteRequested: "memory.write.requested",
  ApprovalRequested: "approval.requested",
  ApprovalResolved: "approval.resolved",
  SignedWriteRequested: "signed.write.requested",
  SignedWriteCompleted: "signed.write.completed",
  AuditRecordAppended: "audit.record.appended",
  WorkflowStateChanged: "workflow.state.changed",
  CircuitBreakerTripped: "circuit.breaker.tripped",
} as const;

export type EventType = (typeof EventTypes)[keyof typeof EventTypes];

/** Maps an event category to its Azure Service Bus error topic. */
export const ErrorTopics = {
  payment: "korenet-payment-errors",
  settlement: "korenet-settlement-errors",
  compliance: "korenet-compliance-errors",
  infrastructure: "korenet-infrastructure-errors",
  vault: "korenet-vault-errors",
} as const;

export type ErrorCategory = keyof typeof ErrorTopics;

/** LICK signature material attached to state-changing envelopes. */
export interface LickSeal {
  readonly agentId: string;
  readonly signature: string; // HMAC-SHA256(base64)
  readonly timestamp: string; // ISO 8601
  readonly nonce: string;
}

export interface EventEnvelope<TPayload = unknown> {
  readonly id: string; // unique envelope id (idempotency key)
  readonly type: EventType;
  readonly specVersion: "1.0";
  readonly source: string; // emitting component
  readonly correlationId: string;
  readonly causationId?: string;
  readonly actorRole: ActorRole;
  readonly occurredAt: string; // ISO 8601
  readonly severity?: Severity;
  /** Present only on state-changing events (fail-closed if required + missing). */
  readonly seal?: LickSeal;
  readonly payload: TPayload;
}

/** Standard error-event payload shape (§7 doctrine). */
export interface ErrorEventPayload {
  readonly errorCode: string;
  readonly message: string;
  readonly category: ErrorCategory;
  readonly component: string;
  readonly retryable: boolean;
  readonly context?: Record<string, unknown>;
}
