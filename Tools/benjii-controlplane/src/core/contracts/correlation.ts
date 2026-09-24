/**
 * Correlation context — the end-to-end tracing envelope that MUST accompany
 * every request, event, and response across the control plane.
 *
 * NON-NEGOTIABLE (KoreNet doctrine):
 *  - `correlationId` is always present.
 *  - `causationId` is included when a message is caused by another message.
 *  - `actorRole` + `commanderContext` carry the command-model authority.
 */

export type ActorRole =
  | "commander"
  | "treasurer"
  | "operator"
  | "joint_operator"
  | "agent"
  | "system";

export interface CommanderContext {
  /** The commander under whose authority this flow executes. */
  readonly commander: string;
  /** Whether an active mandate authorises privileged delegation. */
  readonly mandateActive: boolean;
}

export interface CorrelationContext {
  /** Unique id for this end-to-end flow (RFC 4122 v4). Always present. */
  readonly correlationId: string;
  /** Id of the message/command that caused this one, when applicable. */
  readonly causationId?: string;
  /** The role of the actor initiating the request. */
  readonly actorRole: ActorRole;
  /** Command-model context (commander + mandate state). */
  readonly commanderContext?: CommanderContext;
  /** Verified subject (JWT `sub`) once auth middleware has run. */
  readonly subject?: string;
  /** Tenant scope for multi-tenant retrieval + isolation. */
  readonly tenantId?: string;
  /** Monotonic-ish origin timestamp (ISO 8601). */
  readonly initiatedAt: string;
}

/** Header names used to propagate the context over HTTP / MCP / Graph. */
export const CorrelationHeaders = {
  correlationId: "x-korenet-correlation-id",
  causationId: "x-korenet-causation-id",
  actorRole: "x-korenet-actor-role",
  agentId: "x-korenet-agent-id",
  lickSignature: "x-korenet-lick-signature",
  lickTimestamp: "x-korenet-lick-timestamp",
  lickNonce: "x-korenet-lick-nonce",
} as const;

export type CorrelationHeaderName =
  (typeof CorrelationHeaders)[keyof typeof CorrelationHeaders];
