/**
 * SignedWriteGateway — the ONE sanctioned path for a state change.
 *
 * Pipeline (each step fail-closed):
 *   1. AuthorityGuard.assert(write:<entity>)     — RBAC + delegated authority.
 *   2. LickSigner.sign(body)                      — LICK seal (state-changing).
 *   3. FabricWritePort.execute(..., seal)         — writes ONLY via fabric-proxy.
 *   4. AuditPort.append(...)                      — immutable trail.
 *
 * Emits `signed.write.requested` before and `signed.write.completed` after.
 * On any failure it publishes an error event and returns `Result` err — it
 * NEVER fabricates success and NEVER writes without a seal + authority.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { ControlPlaneError, err, ok, type Result } from "../../core/contracts/errors";
import { EventTypes } from "../../core/contracts/events";
import { newEnvelope } from "../../core/contracts/factory";
import type {
  AuditPort,
  Clock,
  ErrorPublisherPort,
  EventPublisherPort,
  FabricWritePort,
  LickSignerPort,
  Logger,
} from "../../core/ports";
import type { AuthorityGuard } from "../../security/authorityGuard";

const WRITE_TOPIC = "korenet-agent-tasks";

export interface SignedWrite {
  readonly entity: string;
  readonly operation: "upsert" | "insert" | "update" | "delete";
  readonly payload: Record<string, unknown>;
  /** The signing agent (its LICK key is resolved from Key Vault). */
  readonly agentId: string;
}

export class SignedWriteGateway {
  constructor(
    private readonly authority: AuthorityGuard,
    private readonly signer: LickSignerPort,
    private readonly fabric: FabricWritePort,
    private readonly audit: AuditPort,
    private readonly events: EventPublisherPort,
    private readonly errors: ErrorPublisherPort,
    private readonly clock: Clock,
    private readonly log: Logger,
  ) {}

  async write(
    ctx: CorrelationContext,
    req: SignedWrite,
  ): Promise<Result<{ id?: string }>> {
    const action = "write";
    // (1) Authority — throws GovernanceViolation (fail-closed) if denied.
    try {
      this.authority.assert(ctx, action);
    } catch (authError) {
      const e = authError as ControlPlaneError;
      await this.errors.publishError(ctx, {
        errorCode: e.code,
        message: e.message,
        category: "compliance",
        component: "SignedWriteGateway",
        retryable: false,
        context: { entity: req.entity },
      });
      return err(e);
    }

    // Canonical body that gets signed + written (stable serialisation).
    const body = JSON.stringify({
      entity: req.entity,
      operation: req.operation,
      payload: req.payload,
    });

    await this.events.publish(
      WRITE_TOPIC,
      newEnvelope(ctx, this.clock, {
        type: EventTypes.SignedWriteRequested,
        source: "SignedWriteGateway",
        payload: { entity: req.entity, operation: req.operation },
      }),
    );

    // (2) LICK sign.
    const seal = await this.signer.sign(req.agentId, body, "generic");

    // (3) Write via fabric-proxy (fail-closed: no fabricated success).
    const result = await this.fabric.execute(
      ctx,
      req.entity,
      req.operation,
      req.payload,
      seal,
    );
    if (!result.ok) {
      await this.errors.publishError(ctx, {
        errorCode: "FABRIC_WRITE_FAILED",
        message: result.error ?? "fabric-proxy write failed",
        category: "infrastructure",
        component: "SignedWriteGateway",
        retryable: true,
        context: { entity: req.entity },
      });
      return err(
        new ControlPlaneError(
          result.error ?? "fabric-proxy write failed",
          "FABRIC_WRITE_FAILED",
          "infrastructure",
          "HIGH",
          ctx.correlationId,
          true,
          { entity: req.entity },
        ),
      );
    }

    // (4) Immutable audit + completion event.
    await this.audit.append(ctx, action, {
      entity: req.entity,
      operation: req.operation,
      id: result.id,
      agentId: req.agentId,
    });
    await this.events.publish(
      WRITE_TOPIC,
      newEnvelope(ctx, this.clock, {
        type: EventTypes.SignedWriteCompleted,
        source: "SignedWriteGateway",
        payload: { entity: req.entity, ok: true, ...(result.id ? { id: result.id } : {}) },
      }),
    );
    this.log.info("signed write completed", {
      correlationId: ctx.correlationId,
      entity: req.entity,
      id: result.id,
    });
    return ok({ ...(result.id ? { id: result.id } : {}) });
  }
}
