/**
 * HTTP host — exposes the composed control plane over HTTP with NO framework
 * dependency (Node's built-in http). The routing logic lives in the pure,
 * testable `handleRequest`; `createServer` is a thin binding around it.
 *
 * Endpoints:
 *   GET  /health, /healthz               liveness
 *   GET  /metrics                        telemetry counts
 *   GET  /api/v1/controlplane/bindings   wired-service self-report
 *   POST /api/messages                   Teams bot inbound -> router.handle
 */

import { createServer as nodeCreateServer, type Server } from "node:http";

import type { InboundRequest } from "../interfaces/controlPlaneRouter";
import type { ControlPlane } from "../composition/controlPlane";
import { InMemoryTelemetrySink } from "../infrastructure/telemetry/telemetryPublisher";
import { CorrelationHeaders } from "../core/contracts/correlation";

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
] as const;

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
      })();
    });
  });
  server.listen(opts.port);
  return server;
}
