/**
 * Ports (hexagonal / clean-architecture boundaries). Application services depend
 * ONLY on these interfaces; infrastructure provides implementations, wired by
 * the composition root. This keeps the domain testable and swappable.
 */

import type { AgentDescriptor, AgentStatus } from "../contracts/agent";
import type { CorrelationContext } from "../contracts/correlation";
import type {
  ErrorCategory,
  ErrorEventPayload,
  EventEnvelope,
  LickSeal,
} from "../contracts/events";

/** Wall-clock, injected for deterministic tests. */
export interface Clock {
  nowIso(): string;
}

/** Structured logger (never console.* in production paths). */
export interface Logger {
  info(msg: string, fields?: Record<string, unknown>): void;
  warn(msg: string, fields?: Record<string, unknown>): void;
  error(msg: string, fields?: Record<string, unknown>): void;
  child(fields: Record<string, unknown>): Logger;
}

/** EventBus publish side (Azure Service Bus). */
export interface EventPublisherPort {
  publish<T>(topic: string, envelope: EventEnvelope<T>): Promise<void>;
  publishFanOut<T>(topics: readonly string[], envelope: EventEnvelope<T>): Promise<void>;
}

/** EventBus subscribe side (peek-lock discipline). */
export interface EventSubscriberPort {
  subscribe<T>(
    topic: string,
    subscription: string,
    handler: (envelope: EventEnvelope<T>) => Promise<void>,
  ): Promise<void>;
}

/** Publishes standardized error events to the mapped topic. */
export interface ErrorPublisherPort {
  publishError(
    ctx: CorrelationContext,
    payload: ErrorEventPayload,
  ): Promise<void>;
}

/** Immutable audit-trail append. */
export interface AuditPort {
  append(
    ctx: CorrelationContext,
    action: string,
    detail: Record<string, unknown>,
  ): Promise<void>;
}

/** Read-only data access — MUST route through sql-mcp (Azure SQL). */
export interface McpReadPort {
  query<T>(
    ctx: CorrelationContext,
    sql: string,
    params?: readonly unknown[],
  ): Promise<readonly T[]>;
  listTables(ctx: CorrelationContext, schema: string): Promise<readonly string[]>;
}

/** Controlled write gateway — MUST route through fabric-proxy-mcp, LICK-signed. */
export interface FabricWritePort {
  execute(
    ctx: CorrelationContext,
    entity: string,
    operation: "upsert" | "insert" | "update" | "delete",
    payload: Record<string, unknown>,
    seal: LickSeal,
  ): Promise<{ ok: boolean; id?: string; error?: string }>;
}

/** Fleet discovery. */
export interface FleetRegistryPort {
  queryFleet(ctx: CorrelationContext): Promise<readonly AgentDescriptor[]>;
  getAgent(ctx: CorrelationContext, agentId: string): Promise<AgentDescriptor | undefined>;
}

/** Live agent status (the mandatory precheck source). */
export interface AgentStatusPort {
  getAgentStatus(ctx: CorrelationContext, agentId: string): Promise<AgentStatus>;
}

/** Delegated execution to a target agent. */
export interface AgentInvokerPort {
  invoke<TReq, TRes>(
    ctx: CorrelationContext,
    agentId: string,
    request: TReq,
  ): Promise<TRes>;
}

/** VectorMesh unified memory (runtime read-only; writes via signed path). */
export interface MemoryPort {
  retrieve(
    ctx: CorrelationContext,
    query: MemoryQuery,
  ): Promise<readonly MemoryRecord[]>;
  /** Write is only valid via a signed event / fabric-approved path. */
  writeSigned(
    ctx: CorrelationContext,
    record: MemoryWrite,
    seal: LickSeal,
  ): Promise<{ ok: boolean; id?: string }>;
}

export type MemoryLayer =
  | "episodic"
  | "semantic"
  | "operational"
  | "evidence";

export interface MemoryQuery {
  readonly text: string;
  readonly layers: readonly MemoryLayer[];
  readonly topK: number;
  readonly tenantId?: string;
  readonly metadataFilter?: Record<string, string>;
}

export interface MemoryRecord {
  readonly id: string;
  readonly layer: MemoryLayer;
  readonly text: string;
  readonly score: number;
  readonly metadata: Record<string, string>;
}

export interface MemoryWrite {
  readonly layer: MemoryLayer;
  readonly text: string;
  readonly metadata: Record<string, string>;
  readonly koreId: string;
}

/** Outbound Microsoft Graph / Teams messaging. */
export interface GraphMessagePort {
  postChannelMessage(
    ctx: CorrelationContext,
    channelId: string,
    message: string,
  ): Promise<void>;
  postAdaptiveCard(
    ctx: CorrelationContext,
    channelId: string,
    card: Record<string, unknown>,
  ): Promise<void>;
}

/** Event Grid domain-event outbound. */
export interface EventGridPort {
  publishDomainEvent<T>(envelope: EventEnvelope<T>): Promise<void>;
}

/** Telemetry (metrics + traces + Event Hub). */
export interface TelemetryPort {
  counter(name: string, value: number, tags?: Record<string, string>): void;
  histogram(name: string, value: number, tags?: Record<string, string>): void;
  startSpan(name: string, ctx: CorrelationContext): TelemetrySpan;
}

export interface TelemetrySpan {
  setTag(key: string, value: string | number | boolean): void;
  recordError(error: Error): void;
  end(): void;
}

/** LICK signer/verifier (HMAC key from Key Vault, never inline). */
export interface LickSignerPort {
  sign(
    agentId: string,
    body: string,
    category: ErrorCategory | "generic",
  ): Promise<LickSeal>;
  verify(body: string, seal: LickSeal): Promise<boolean>;
}

/** JWT verification (Entra; public key from Key Vault). */
export interface JwtVerifierPort {
  verify(token: string): Promise<{ subject: string; scopes: readonly string[] }>;
}
