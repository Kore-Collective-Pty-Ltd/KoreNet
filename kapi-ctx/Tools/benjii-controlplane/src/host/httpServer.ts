/**
 * HTTP host — exposes the composed control plane over HTTP with NO framework
 * dependency (Node's built-in http). The routing logic lives in the pure,
 * testable `handleRequest`; `createServer` is a thin binding around it.
 *
 * Endpoints:
 *   GET  /health, /healthz                             liveness
 *   GET  /metrics                                      telemetry counts
 *   GET  /api/v1/controlplane/bindings                 wired-service self-report
 *   POST /api/messages                                 Teams bot inbound -> router.handle
 *
 *   Sovereignty / compliance / governance (Top-50 modules):
 *   POST /api/v1/controlplane/sovereignty/residency/evaluate
 *   POST /api/v1/controlplane/sovereignty/access/assert
 *   GET  /api/v1/controlplane/compliance/evidence/chain
 *   POST /api/v1/controlplane/compliance/evidence/packs
 *   GET  /api/v1/controlplane/governance/dependencies
 *   POST /api/v1/controlplane/governance/dependencies/concentration
 *   GET  /api/v1/controlplane/governance/critical-operations
 *   POST /api/v1/controlplane/governance/critical-operations/assess
 *   POST /api/v1/controlplane/governance/incidents
 *   POST /api/v1/controlplane/governance/explainability
 *   POST /api/v1/controlplane/governance/override
 *   POST /api/v1/controlplane/governance/policy/decide      (only when policy engine configured)
 *   POST /api/v1/controlplane/memory/recall                 (VectorMesh unified-memory read)
 *   POST /api/v1/controlplane/memory/remember               (VectorMesh LICK-signed write)
 */

import { createServer as nodeCreateServer, type Server } from "node:http";

import type { InboundRequest } from "../interfaces/controlPlaneRouter";
import type { ControlPlane } from "../composition/controlPlane";
import { InMemoryTelemetrySink } from "../infrastructure/telemetry/telemetryPublisher";
import {
  CorrelationHeaders,
  type ActorRole,
  type CorrelationContext,
} from "../core/contracts/correlation";
import { newCorrelationContext } from "../core/contracts/factory";
import { ControlPlaneError } from "../core/contracts/errors";
import type { Clock } from "../core/ports";
import type { LickSeal } from "../core/contracts/events";
import type { Region } from "../sovereignty/policies/dataResidencyPolicyEngine";
import type { Regime } from "../compliance/evidence/complianceEvidencePackService";
import type { Severity as IncidentSeverity } from "../governance/incidentCommandService";
import type { ActionRisk } from "../governance/explainabilityEnvelopeBuilder";
import type { MemoryLayer } from "../core/ports";

export interface HttpRequestLike {
  readonly method: string;
  readonly path: string;
  readonly headers: Readonly<Record<string, string | undefined>>;
  readonly body: unknown;
}

export interface HttpResult {
  readonly status: number;
  readonly body: unknown;
}

const WIRED_SERVICES = [
  "router",
  "route",
  "fleet",
  "signedWrite",
  "approvals",
  "collaboration",
  "planner",
  "prompts",
  "retrieval",
  "stitcher",
  "handoff",
  "authority",
  // Sovereignty / compliance / governance (Top-50 modules).
  "dataResidency",
  "sovereignAccess",
  "evidenceStore",
  "compliancePacks",
  "thirdPartyDependencies",
  "incidents",
  "criticalOperations",
  "explainability",
  "humanOverride",
  "policyDecision",
  "memory",
  "memoryStore",
] as const;

const VALID_ROLES: readonly ActorRole[] = [
  "commander",
  "treasurer",
  "operator",
  "joint_operator",
  "agent",
  "system",
];
const REGIONS: readonly Region[] = ["za-north", "za-west", "eu", "uk", "us", "other"];
const REGIMES: readonly Regime[] = ["FICA", "FAIS", "POPIA", "AML"];
const SEVERITIES: readonly IncidentSeverity[] = ["SEV1", "SEV2", "SEV3", "SEV4"];
const RISKS: readonly ActionRisk[] = ["low", "medium", "high", "restricted"];
const DISPOSITIONS = ["halt", "approve", "modify"] as const;
const MEMORY_LAYERS: readonly MemoryLayer[] = [
  "episodic",
  "semantic",
  "operational",
  "evidence",
];
const CP_PREFIX = "/api/v1/controlplane/";

/** Build a CorrelationContext from inbound headers (mirrors the router). */
function contextFromHeaders(
  clock: Clock,
  headers: Readonly<Record<string, string | undefined>>,
): CorrelationContext {
  const headerRole = headers[CorrelationHeaders.actorRole];
  const actorRole: ActorRole = VALID_ROLES.includes(headerRole as ActorRole)
    ? (headerRole as ActorRole)
    : "agent";
  const correlationId = headers[CorrelationHeaders.correlationId];
  const causationId = headers[CorrelationHeaders.causationId];
  const subject = headers["x-korenet-subject"];
  const mandateActive = headers["x-korenet-mandate-active"] === "true";
  const commander = headers["x-korenet-commander"];
  return newCorrelationContext(clock, {
    actorRole,
    ...(correlationId ? { correlationId } : {}),
    ...(causationId ? { causationId } : {}),
    ...(subject ? { subject } : {}),
    ...(actorRole === "commander"
      ? { commanderContext: { commander: commander ?? "commander", mandateActive } }
      : {}),
  });
}

/** Map a fail-closed domain error to an HTTP status code. */
function statusForError(e: ControlPlaneError): number {
  if (e.code === "GOVERNANCE_VIOLATION") return 403;
  if (e.code === "UNKNOWN_CRITICAL_OP") return 404;
  return e.retryable ? 503 : 500;
}

function errorBody(e: ControlPlaneError): HttpResult {
  return {
    status: statusForError(e),
    body: {
      ok: false,
      error: e.code,
      message: e.message,
      correlationId: e.correlationId,
    },
  };
}

function badRequest(message: string, correlationId?: string): HttpResult {
  return {
    status: 400,
    body: {
      ok: false,
      error: "VALIDATION",
      message,
      ...(correlationId ? { correlationId } : {}),
    },
  };
}

/** Run a handler that may throw a fail-closed ControlPlaneError -> HTTP status. */
async function guarded(fn: () => Promise<HttpResult>): Promise<HttpResult> {
  try {
    return await fn();
  } catch (e) {
    if (e instanceof ControlPlaneError) return errorBody(e);
    throw e;
  }
}

function asStringArray(v: unknown): string[] {
  return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
}

/** Pure request handler — unit-testable without binding a socket. */
export async function handleRequest(
  cp: ControlPlane,
  req: HttpRequestLike,
): Promise<HttpResult> {
  const method = req.method.toUpperCase();

  if (method === "GET" && (req.path === "/health" || req.path === "/healthz")) {
    return { status: 200, body: { status: "healthy", service: "benjii-controlplane" } };
  }

  if (method === "GET" && req.path === "/metrics") {
    const sink = cp.telemetrySink;
    const counts =
      sink instanceof InMemoryTelemetrySink
        ? { metrics: sink.metrics.length, spans: sink.spans.length }
        : {};
    return { status: 200, body: { service: "benjii-controlplane", ...counts } };
  }

  if (method === "GET" && req.path === "/api/v1/controlplane/bindings") {
    return {
      status: 200,
      body: {
        service: "benjii-controlplane",
        wired: WIRED_SERVICES.filter((k) => cp[k] !== undefined),
      },
    };
  }

  if (method === "POST" && req.path === "/api/messages") {
    const payload = (req.body ?? {}) as {
      intent?: string;
      body?: unknown;
      preferredAgentId?: string;
    };
    if (!payload.intent) {
      return { status: 400, body: { error: "missing intent" } };
    }
    const auth = req.headers["authorization"];
    const token = auth?.toLowerCase().startsWith("bearer ")
      ? auth.slice(7)
      : undefined;
    const inbound: InboundRequest = {
      headers: req.headers,
      intent: payload.intent,
      body: payload.body ?? {},
      ...(token ? { token } : {}),
      ...(payload.preferredAgentId ? { preferredAgentId: payload.preferredAgentId } : {}),
    };
    const result = await cp.router.handle(inbound);
    if (result.ok) {
      return {
        status: 200,
        body: {
          ok: true,
          correlationId: (result.value as { decision: { correlationId: string } }).decision
            .correlationId,
          decision: (result.value as { decision: unknown }).decision,
        },
      };
    }
    return {
      status: result.error.code === "GOVERNANCE_VIOLATION" ? 403 : 502,
      body: {
        ok: false,
        error: result.error.code,
        message: result.error.message,
        correlationId: result.error.correlationId,
      },
    };
  }

  // --- Sovereignty / compliance / governance module endpoints ---
  if (req.path.startsWith(CP_PREFIX)) {
    const ctx = contextFromHeaders(cp.clock, req.headers);
    const body = (req.body ?? {}) as Record<string, unknown>;

    // Sovereignty: data-residency evaluation (deny-by-default).
    if (method === "POST" && req.path === `${CP_PREFIX}sovereignty/residency/evaluate`) {
      const entity = typeof body.entity === "string" ? body.entity : undefined;
      const region = body.region as Region;
      if (!entity || !REGIONS.includes(region)) {
        return badRequest("entity (string) and valid region required", ctx.correlationId);
      }
      const decision = cp.dataResidency.evaluate(ctx, entity, region);
      return { status: 200, body: { ok: true, correlationId: ctx.correlationId, decision } };
    }

    // Sovereignty: fail-closed access assertion (throws GovernanceViolation when denied).
    if (method === "POST" && req.path === `${CP_PREFIX}sovereignty/access/assert`) {
      const entity = typeof body.entity === "string" ? body.entity : undefined;
      const callerRegion = body.callerRegion as Region;
      if (!entity || !REGIONS.includes(callerRegion)) {
        return badRequest("entity (string) and valid callerRegion required", ctx.correlationId);
      }
      return guarded(async () => {
        await cp.sovereignAccess.assert(ctx, { entity, callerRegion });
        return { status: 200, body: { ok: true, allowed: true, correlationId: ctx.correlationId } };
      });
    }

    // Compliance: verify the immutable evidence hash-chain (read-only).
    if (method === "GET" && req.path === `${CP_PREFIX}compliance/evidence/chain`) {
      const chain = await cp.evidenceStore.verifyChain();
      return { status: 200, body: { ok: true, correlationId: ctx.correlationId, chain } };
    }

    // Compliance: generate a LICK-signed, WORM-anchored evidence pack.
    if (method === "POST" && req.path === `${CP_PREFIX}compliance/evidence/packs`) {
      const caseRef = typeof body.caseRef === "string" ? body.caseRef : undefined;
      const regime = body.regime as Regime;
      if (!caseRef || !REGIMES.includes(regime)) {
        return badRequest("caseRef (string) and valid regime required", ctx.correlationId);
      }
      const result = await cp.compliancePacks.generate(ctx, caseRef, regime);
      if (result.ok) {
        return {
          status: 201,
          body: { ok: true, correlationId: ctx.correlationId, pack: result.value },
        };
      }
      return errorBody(result.error);
    }

    // Governance: third-party dependency inventory.
    if (method === "GET" && req.path === `${CP_PREFIX}governance/dependencies`) {
      return {
        status: 200,
        body: {
          ok: true,
          correlationId: ctx.correlationId,
          dependencies: cp.thirdPartyDependencies.list(ctx),
        },
      };
    }

    // Governance: concentration-risk findings.
    if (method === "POST" && req.path === `${CP_PREFIX}governance/dependencies/concentration`) {
      const threshold = typeof body.threshold === "number" ? body.threshold : 1;
      return {
        status: 200,
        body: {
          ok: true,
          correlationId: ctx.correlationId,
          findings: cp.thirdPartyDependencies.concentration(ctx, threshold),
        },
      };
    }

    // Governance: critical-operation map.
    if (method === "GET" && req.path === `${CP_PREFIX}governance/critical-operations`) {
      return {
        status: 200,
        body: {
          ok: true,
          correlationId: ctx.correlationId,
          operations: cp.criticalOperations.list(ctx),
        },
      };
    }

    // Governance: impact-tolerance assessment (404 on unknown op, fail-closed).
    if (method === "POST" && req.path === `${CP_PREFIX}governance/critical-operations/assess`) {
      const id = typeof body.id === "string" ? body.id : undefined;
      const observedMins = typeof body.observedMins === "number" ? body.observedMins : undefined;
      if (!id || observedMins === undefined) {
        return badRequest("id (string) and observedMins (number) required", ctx.correlationId);
      }
      return guarded(async () => {
        const assessment = cp.criticalOperations.assessTolerance(ctx, id, observedMins);
        return { status: 200, body: { ok: true, correlationId: ctx.correlationId, assessment } };
      });
    }

    // Governance: declare an incident (immutable audit + SEV1/2 error escalation).
    if (method === "POST" && req.path === `${CP_PREFIX}governance/incidents`) {
      const severity = body.severity as IncidentSeverity;
      const title = typeof body.title === "string" ? body.title : undefined;
      const declaredBy = typeof body.declaredBy === "string" ? body.declaredBy : undefined;
      const criticalOps = asStringArray(body.criticalOps);
      if (!SEVERITIES.includes(severity) || !title || !declaredBy) {
        return badRequest(
          "valid severity (SEV1-4), title (string), declaredBy (string) required",
          ctx.correlationId,
        );
      }
      const incident = await cp.incidents.declare(ctx, {
        severity,
        title,
        declaredBy,
        criticalOps,
      });
      return { status: 201, body: { ok: true, correlationId: ctx.correlationId, incident } };
    }

    // Governance: build an explainability envelope (high/restricted -> human approval).
    if (method === "POST" && req.path === `${CP_PREFIX}governance/explainability`) {
      const model = typeof body.model === "string" ? body.model : undefined;
      const decision = typeof body.decision === "string" ? body.decision : undefined;
      const risk = body.risk as ActionRisk;
      const inputsSummary = typeof body.inputsSummary === "string" ? body.inputsSummary : undefined;
      if (!model || !decision || !RISKS.includes(risk) || inputsSummary === undefined) {
        return badRequest(
          "model, decision, inputsSummary (strings) and valid risk required",
          ctx.correlationId,
        );
      }
      const envelope = cp.explainability.build(ctx, {
        model,
        decision,
        risk,
        inputsSummary,
        evidenceRefs: asStringArray(body.evidenceRefs),
        promptProvenance: asStringArray(body.promptProvenance),
      });
      return { status: 200, body: { ok: true, correlationId: ctx.correlationId, envelope } };
    }

    // Governance: human override (privileged + LICK-signed + audited, fail-closed).
    if (method === "POST" && req.path === `${CP_PREFIX}governance/override`) {
      const r = (body.request ?? {}) as Record<string, unknown>;
      const targetAction = typeof r.targetAction === "string" ? r.targetAction : undefined;
      const disposition = r.disposition as (typeof DISPOSITIONS)[number];
      const reason = typeof r.reason === "string" ? r.reason : undefined;
      const operatorSub = typeof r.operatorSub === "string" ? r.operatorSub : undefined;
      const seal = body.seal as LickSeal | undefined;
      if (!targetAction || !DISPOSITIONS.includes(disposition) || !reason || !operatorSub) {
        return badRequest(
          "request.targetAction, request.disposition (halt|approve|modify), request.reason, request.operatorSub required",
          ctx.correlationId,
        );
      }
      return guarded(async () => {
        await cp.humanOverride.invoke(
          ctx,
          { targetAction, disposition, reason, operatorSub },
          seal,
        );
        return {
          status: 200,
          body: {
            ok: true,
            correlationId: ctx.correlationId,
            applied: { targetAction, disposition },
          },
        };
      });
    }

    // Governance: attribute-based policy decision (present only when configured).
    if (method === "POST" && req.path === `${CP_PREFIX}governance/policy/decide`) {
      if (!cp.policyDecision) {
        return {
          status: 501,
          body: {
            ok: false,
            error: "POLICY_ENGINE_NOT_CONFIGURED",
            correlationId: ctx.correlationId,
          },
        };
      }
      const action = typeof body.action === "string" ? body.action : undefined;
      if (!action) {
        return badRequest("action (string) required", ctx.correlationId);
      }
      const decision = cp.policyDecision.evaluate({
        action,
        ctx,
        ...(body.resource && typeof body.resource === "object"
          ? { resource: body.resource as Record<string, unknown> }
          : {}),
        ...(body.attributes && typeof body.attributes === "object"
          ? { attributes: body.attributes as Record<string, unknown> }
          : {}),
      });
      return { status: 200, body: { ok: true, correlationId: ctx.correlationId, decision } };
    }

    // Unified memory (VectorMesh): recall — read-only layer-scoped retrieval.
    if (method === "POST" && req.path === `${CP_PREFIX}memory/recall`) {
      const layer = body.layer as MemoryLayer;
      const text = typeof body.text === "string" ? body.text : undefined;
      if (!MEMORY_LAYERS.includes(layer) || !text) {
        return badRequest(
          "valid layer (episodic|semantic|operational|evidence) and text (string) required",
          ctx.correlationId,
        );
      }
      const topK = typeof body.topK === "number" ? body.topK : 8;
      const metadataFilter =
        body.metadataFilter && typeof body.metadataFilter === "object"
          ? (body.metadataFilter as Record<string, string>)
          : undefined;
      const records = await cp.memoryStore.recall(ctx, layer, text, topK, metadataFilter);
      return {
        status: 200,
        body: { ok: true, correlationId: ctx.correlationId, records },
      };
    }

    // Unified memory (VectorMesh): remember — LICK-signed write (fail-closed).
    if (method === "POST" && req.path === `${CP_PREFIX}memory/remember`) {
      const layer = body.layer as MemoryLayer;
      const text = typeof body.text === "string" ? body.text : undefined;
      const koreId = typeof body.koreId === "string" ? body.koreId : undefined;
      const metadata =
        body.metadata && typeof body.metadata === "object"
          ? (body.metadata as Record<string, string>)
          : {};
      const seal = body.seal as LickSeal | undefined;
      if (!MEMORY_LAYERS.includes(layer) || !text || !koreId) {
        return badRequest(
          "valid layer, text (string), koreId (string) required",
          ctx.correlationId,
        );
      }
      if (!seal?.signature) {
        return {
          status: 403,
          body: {
            ok: false,
            error: "MEMORY_WRITE_UNSIGNED",
            message: "a LICK seal is required to write memory",
            correlationId: ctx.correlationId,
          },
        };
      }
      const result = await cp.memoryStore.remember(ctx, layer, text, metadata, koreId, seal);
      return {
        status: result.ok ? 201 : 502,
        body: { ok: result.ok, correlationId: ctx.correlationId, ...(result.id ? { id: result.id } : {}) },
      };
    }

    return { status: 404, body: { ok: false, error: "not found", correlationId: ctx.correlationId } };
  }

  return { status: 404, body: { error: "not found" } };
}

export interface HttpHostOptions {
  readonly port: number;
}

/** Bind the pure handler to a Node http server. */
export function createServer(cp: ControlPlane, opts: HttpHostOptions): Server {
  const server = nodeCreateServer((req, res) => {
    const chunks: Buffer[] = [];
    req.on("data", (c: Buffer) => chunks.push(c));
    req.on("end", () => {
      void (async () => {
        let parsed: unknown = {};
        if (chunks.length > 0) {
          try {
            parsed = JSON.parse(Buffer.concat(chunks).toString("utf8"));
          } catch {
            res.writeHead(400, { "content-type": "application/json" });
            res.end(JSON.stringify({ error: "invalid json body" }));
            return;
          }
        }
        const headers: Record<string, string | undefined> = {};
        for (const [k, v] of Object.entries(req.headers)) {
          headers[k] = Array.isArray(v) ? v.join(",") : v;
        }
        const result = await handleRequest(cp, {
          method: req.method ?? "GET",
          path: (req.url ?? "/").split("?")[0] ?? "/",
          headers,
          body: parsed,
        });
        res.writeHead(result.status, {
          "content-type": "application/json",
          [CorrelationHeaders.correlationId]:
            headers[CorrelationHeaders.correlationId] ?? "",
        });
        res.end(JSON.stringify(result.body));
      })().catch(() => {
        // Last-resort guard: an unexpected error in a route handler must NEVER
        // become an unhandled promise rejection that crashes the host process.
        // Return a structured 500 instead (fail-closed availability).
        try {
          if (!res.headersSent) {
            res.writeHead(500, { "content-type": "application/json" });
          }
          res.end(JSON.stringify({ ok: false, error: "INTERNAL" }));
        } catch {
          /* socket already closed — nothing further to do */
        }
      });
    });
  });
  server.listen(opts.port);
  return server;
}
