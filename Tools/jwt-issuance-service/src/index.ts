/**
 * KoreNet JWT Issuance Service
 *
 * Mints RS256, role-scoped JSON Web Tokens under Bryan orchestration authority.
 *
 * Endpoints:
 *   GET  /health        — liveness/readiness probe
 *   POST /auth/token    — issue a scoped RS256 token
 *
 * Security posture:
 *   - RS256 only (asymmetric); no unsigned tokens are possible.
 *   - Private key sourced from env/Key Vault, never hardcoded.
 *   - Every token carries: sub, role, permissions, authority=Bryan, exp, iat, jti, iss, aud.
 *   - jti makes every token unique — no shared tokens.
 *   - Callers must authenticate (projected ServiceAccount token, TokenReview) and be
 *     allowlisted for the requested subject/role/audience — see callerAuth.ts.
 *   - Errors are logged AND routed to the mapped EventBus topic; no silent failures.
 */

import express, { type Request, type Response, type NextFunction } from "express";
import { v4 as uuidv4 } from "uuid";
import { z } from "zod";
import { logger } from "./logger";
import { isRole, ROLE_PERMISSIONS } from "./roles";
import { issueToken, getJwks } from "./jwt";
import { publishErrorEvent, publishAuditEvent } from "./eventbus";
import {
  bearerToken,
  callerAudience,
  isAuthorised,
  kubernetesTokenReview,
  loadCallerPolicy,
  type TokenReviewer,
} from "./callerAuth";

const app = express();
app.use(express.json({ limit: "16kb" }));

// Attach a correlationId to every request (honour an inbound one if present).
app.use((req: Request, _res: Response, next: NextFunction) => {
  const inbound = req.header("x-correlation-id");
  (req as Request & { correlationId: string }).correlationId =
    inbound && inbound.trim().length > 0 ? inbound : uuidv4();
  next();
});

let tokenReviewer: TokenReviewer = kubernetesTokenReview;

/** Test seam: replace the TokenReview call. */
export function setTokenReviewer(reviewer: TokenReviewer): void {
  tokenReviewer = reviewer;
}

async function rejectCaller(
  res: Response,
  correlationId: string,
  status: 401 | 403 | 503,
  code: string,
  message: string,
  context: Record<string, unknown>,
): Promise<Response> {
  logger.warn(`Rejected token request — ${message}`, {
    correlationId,
    severity: status === 503 ? "HIGH" : "MEDIUM",
    code,
    ...context,
  });
  await publishErrorEvent({
    correlationId,
    severity: status === 503 ? "HIGH" : "MEDIUM",
    topic: "korenet-vault-errors",
    code,
    message,
    category: "auth",
    context,
  });
  return res.status(status).json({ error: code.toLowerCase(), correlationId });
}

const MAX_TTL_SECONDS = 3600; // 1 hour ceiling on token lifetime.

const TokenRequestSchema = z.object({
  subject: z.string().min(1, "subject is required"),
  role: z.string().min(1, "role is required"),
  expiresInSeconds: z
    .number()
    .int()
    .positive()
    .max(MAX_TTL_SECONDS)
    .optional()
    .default(900),
  audience: z.enum(["korenet-agents", "korenet-fleet"]).optional(),
});

app.get("/health", (_req: Request, res: Response) => {
  res.status(200).json({ status: "ok", service: "jwt-issuance-service" });
});

// Liveness — process is up and the event loop is responsive.
app.get("/healthz", (_req: Request, res: Response) => {
  res.status(200).json({ status: "alive", service: "jwt-issuance-service" });
});

// Readiness — signing key is loadable; if not, we must NOT receive traffic.
app.get("/readyz", async (_req: Request, res: Response) => {
  try {
    await getJwks();
    res.status(200).json({ status: "ready" });
  } catch (err) {
    res.status(503).json({
      status: "not_ready",
      reason: err instanceof Error ? err.message : "key_unavailable",
    });
  }
});

// Public JWKS — ecosystem consumers verify RS256 tokens against this.
app.get("/.well-known/jwks.json", async (req: Request, res: Response) => {
  const correlationId = (req as Request & { correlationId: string }).correlationId;
  try {
    const jwks = await getJwks();
    res.set("Cache-Control", "public, max-age=300");
    res.status(200).json(jwks);
  } catch (err) {
    logger.error("JWKS unavailable", {
      correlationId,
      severity: "HIGH",
      error: err instanceof Error ? err.message : String(err),
    });
    res.status(503).json({ error: "jwks_unavailable", correlationId });
  }
});

app.post("/auth/token", async (req: Request, res: Response) => {
  const correlationId = (req as Request & { correlationId: string }).correlationId;

  const parsed = TokenRequestSchema.safeParse(req.body);
  if (!parsed.success) {
    logger.warn("Rejected token request — validation failed", {
      correlationId,
      severity: "LOW",
      issues: parsed.error.issues.map((i) => ({ path: i.path, message: i.message })),
    });
    return res.status(400).json({
      error: "invalid_request",
      correlationId,
      details: parsed.error.issues.map((i) => i.message),
    });
  }

  const { subject, role, expiresInSeconds } = parsed.data;
  const audience = parsed.data.audience ?? (process.env.JWT_AUDIENCE as typeof parsed.data.audience) ?? "korenet-agents";

  if (!isRole(role)) {
    logger.warn("Rejected token request — unknown role", {
      correlationId,
      severity: "MEDIUM",
      requestedRole: role,
    });
    return res.status(400).json({
      error: "unknown_role",
      correlationId,
      allowedRoles: Object.keys(ROLE_PERMISSIONS),
    });
  }

  const policy = loadCallerPolicy();
  if (!policy) {
    return rejectCaller(res, correlationId, 503, "CALLER_POLICY_UNAVAILABLE", "caller policy missing or invalid", { sub: subject, role });
  }
  const callerToken = bearerToken(req.header("authorization"));
  if (!callerToken) {
    return rejectCaller(res, correlationId, 401, "CALLER_UNAUTHENTICATED", "no caller credential", { sub: subject, role });
  }
  let caller: string | null;
  try {
    caller = await tokenReviewer(callerToken, callerAudience());
  } catch (err) {
    return rejectCaller(res, correlationId, 503, "CALLER_REVIEW_UNAVAILABLE", "caller credential could not be verified", {
      sub: subject,
      role,
      error: err instanceof Error ? err.message : String(err),
    });
  }
  if (!caller) {
    return rejectCaller(res, correlationId, 401, "CALLER_UNAUTHENTICATED", "caller credential rejected", { sub: subject, role });
  }
  if (!isAuthorised(policy, caller, { subject, role, audience })) {
    return rejectCaller(res, correlationId, 403, "CALLER_FORBIDDEN", "caller not allowed this subject/role/audience", {
      caller,
      sub: subject,
      role,
      audience,
    });
  }

  try {
    const issued = await issueToken({ subject, role, expiresInSeconds, audience });

    logger.info("Issued JWT", {
      correlationId,
      severity: "LOW",
      caller,
      sub: subject,
      role,
      jti: issued.jti,
      expiresAt: issued.expiresAt,
    });

    // Cross-integration: record on the ecosystem audit trail + task bus.
    await publishAuditEvent({
      correlationId,
      topic: "korenet-audit-trail",
      action: "jwt.issued",
      subject,
      context: { caller, role, jti: issued.jti, expiresAt: issued.expiresAt, permissions: issued.claims.permissions },
    });
    await publishAuditEvent({
      correlationId,
      topic: "korenet-agent-tasks",
      action: "jwt.issued",
      subject,
      context: { role, jti: issued.jti },
    });

    return res.status(201).json({
      access_token: issued.token,
      token_type: "Bearer",
      expires_at: issued.expiresAt,
      jti: issued.jti,
      claims: issued.claims,
      correlationId,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    logger.error("Token issuance failed", {
      correlationId,
      severity: "HIGH",
      sub: subject,
      role,
      error: message,
    });
    // Auth/token error → korenet-vault-errors (per error routing table).
    await publishErrorEvent({
      correlationId,
      severity: "HIGH",
      topic: "korenet-vault-errors",
      code: "TOKEN_ISSUANCE_FAILED",
      message,
      category: "auth",
      context: { sub: subject, role },
    });
    return res.status(500).json({ error: "token_issuance_failed", correlationId });
  }
});

const PORT = Number(process.env.PORT ?? 8081);

if (require.main === module) {
  app.listen(PORT, () => {
    logger.info("JWT issuance service listening", {
      correlationId: "startup",
      severity: "LOW",
      port: PORT,
    });
  });
}

export { app };
