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
 *   - Errors are logged AND routed to the mapped EventBus topic; no silent failures.
 */

import express, { type Request, type Response, type NextFunction } from "express";
import { v4 as uuidv4 } from "uuid";
import { z } from "zod";
import { logger } from "./logger";
import { isRole, ROLE_PERMISSIONS } from "./roles";
import { issueToken } from "./jwt";
import { publishErrorEvent } from "./eventbus";

const app = express();
app.use(express.json({ limit: "16kb" }));

// Attach a correlationId to every request (honour an inbound one if present).
app.use((req: Request, _res: Response, next: NextFunction) => {
  const inbound = req.header("x-correlation-id");
  (req as Request & { correlationId: string }).correlationId =
    inbound && inbound.trim().length > 0 ? inbound : uuidv4();
  next();
});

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
});

app.get("/health", (_req: Request, res: Response) => {
  res.status(200).json({ status: "ok", service: "jwt-issuance-service" });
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

  try {
    const issued = await issueToken({ subject, role, expiresInSeconds });

    logger.info("Issued JWT", {
      correlationId,
      severity: "LOW",
      sub: subject,
      role,
      jti: issued.jti,
      expiresAt: issued.expiresAt,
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
