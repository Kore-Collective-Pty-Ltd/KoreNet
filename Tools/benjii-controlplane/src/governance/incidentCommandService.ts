/**
 * IncidentCommandService (governance / operational resilience) — declares
 * incidents, assigns severity, and records an immutable audit trail.
 *
 * Declaration is a governed, auditable act: every declaration is appended via
 * {@link AuditPort} (immutable trail, `incident.declared` action) and, for
 * high-severity incidents, best-effort published as an infrastructure error
 * event for fleet visibility. Recovery/replay is driven by the returned
 * incident id + the critical-operation map.
 */

import type { CorrelationContext } from "../core/contracts/correlation";
import type { AuditPort, ErrorPublisherPort } from "../core/ports";

export type Severity = "SEV1" | "SEV2" | "SEV3" | "SEV4";

export interface DeclareInput {
  readonly severity: Severity;
  readonly title: string;
  /** Critical-operation ids impacted (see CriticalOperationMapService). */
  readonly criticalOps: readonly string[];
  readonly declaredBy: string;
}

export interface Incident extends DeclareInput {
  readonly id: string;
  readonly at: string;
}

export class IncidentCommandService {
  constructor(
    private readonly audit: AuditPort,
    private readonly clock: { nowIso(): string },
    /** Optional: raise high-severity incidents to the fleet error topic. */
    private readonly errors?: ErrorPublisherPort,
    private readonly idFactory: () => string = () => `INC-${Date.now()}`,
  ) {}

  async declare(ctx: CorrelationContext, input: DeclareInput): Promise<Incident> {
    const incident: Incident = {
      ...input,
      id: this.idFactory(),
      at: this.clock.nowIso(),
    };

    // Immutable trail first — declaration must be recorded even if alerting fails.
    await this.audit.append(ctx, "incident.declared", {
      incidentId: incident.id,
      severity: incident.severity,
      title: incident.title,
      criticalOps: incident.criticalOps,
      declaredBy: incident.declaredBy,
    });

    if (this.errors && (incident.severity === "SEV1" || incident.severity === "SEV2")) {
      await this.errors
        .publishError(ctx, {
          errorCode: "INCIDENT_DECLARED",
          message: `${incident.severity} incident declared: ${incident.title}`,
          category: "infrastructure",
          component: "incident-command",
          retryable: false,
          context: {
            incidentId: incident.id,
            criticalOps: incident.criticalOps,
          },
        })
        .catch(() => undefined);
    }

    return incident;
  }
}
