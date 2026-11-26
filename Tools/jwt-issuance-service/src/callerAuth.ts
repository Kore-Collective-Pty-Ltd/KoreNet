/**
 * Caller authentication for POST /auth/token.
 *
 * Callers present a Kubernetes projected ServiceAccount token (audience
 * JWT_ISSUANCE_CALLER_AUDIENCE, default "jwt-issuance") as a Bearer token. It is
 * verified with the TokenReview API, and the resulting
 * "system:serviceaccount:<ns>:<name>" identity must be listed in
 * JWT_ISSUANCE_CALLERS with the requested subject, role and audience.
 *
 * Fail closed: no or invalid policy -> 503; TokenReview unavailable -> 503.
 */

import { readFileSync } from "fs";
import https from "https";

export interface CallerGrant {
  subjects: string[];
  roles: string[];
  audiences: string[];
}

export type CallerPolicy = Record<string, CallerGrant>;

export type TokenReviewer = (token: string, audience: string) => Promise<string | null>;

const SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount";

export function callerAudience(): string {
  return process.env.JWT_ISSUANCE_CALLER_AUDIENCE || "jwt-issuance";
}

function stringList(value: unknown): value is string[] {
  return Array.isArray(value) && value.length > 0 && value.every((v) => typeof v === "string" && v.length > 0);
}

export function loadCallerPolicy(raw: string | undefined = process.env.JWT_ISSUANCE_CALLERS): CallerPolicy | null {
  if (!raw || !raw.trim()) {
    return null;
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    return null;
  }
  const policy: CallerPolicy = {};
  for (const [caller, grant] of Object.entries(parsed as Record<string, unknown>)) {
    const g = grant as Partial<CallerGrant> | null;
    if (!caller.startsWith("system:serviceaccount:") || !g || !stringList(g.subjects) || !stringList(g.roles) || !stringList(g.audiences)) {
      return null;
    }
    policy[caller] = { subjects: g.subjects, roles: g.roles, audiences: g.audiences };
  }
  return Object.keys(policy).length > 0 ? policy : null;
}

export function isAuthorised(
  policy: CallerPolicy,
  caller: string,
  request: { subject: string; role: string; audience: string },
): boolean {
  const grant = policy[caller];
  return (
    !!grant &&
    grant.subjects.includes(request.subject) &&
    grant.roles.includes(request.role) &&
    grant.audiences.includes(request.audience)
  );
}

export function bearerToken(header: string | undefined): string | null {
  if (!header) {
    return null;
  }
  const match = /^Bearer\s+(\S+)$/i.exec(header.trim());
  return match ? match[1] : null;
}

/** TokenReview against the in-cluster API server. Returns the username, or null if not authenticated. */
export const kubernetesTokenReview: TokenReviewer = (token, audience) =>
  new Promise((resolve, reject) => {
    const host = process.env.KUBERNETES_SERVICE_HOST;
    const port = process.env.KUBERNETES_SERVICE_PORT || "443";
    if (!host) {
      reject(new Error("KUBERNETES_SERVICE_HOST not set"));
      return;
    }
    let ownToken: string;
    let ca: Buffer;
    try {
      ownToken = readFileSync(`${SA_DIR}/token`, "utf8").trim();
      ca = readFileSync(`${SA_DIR}/ca.crt`);
    } catch (err) {
      reject(err);
      return;
    }
    const body = JSON.stringify({
      apiVersion: "authentication.k8s.io/v1",
      kind: "TokenReview",
      spec: { token, audiences: [audience] },
    });
    const req = https.request(
      {
        host,
        port,
        path: "/apis/authentication.k8s.io/v1/tokenreviews",
        method: "POST",
        ca,
        timeout: 5000,
        headers: {
          Authorization: `Bearer ${ownToken}`,
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(body),
        },
      },
      (res) => {
        let data = "";
        res.on("data", (chunk) => (data += chunk));
        res.on("end", () => {
          if (res.statusCode !== 201 && res.statusCode !== 200) {
            reject(new Error(`TokenReview HTTP ${res.statusCode}`));
            return;
          }
          try {
            const status = JSON.parse(data).status ?? {};
            const audiences: unknown = status.audiences;
            const audienceOk = Array.isArray(audiences) && audiences.includes(audience);
            resolve(status.authenticated === true && audienceOk && typeof status.user?.username === "string" ? status.user.username : null);
          } catch (err) {
            reject(err);
          }
        });
      },
    );
    req.on("timeout", () => req.destroy(new Error("TokenReview timed out")));
    req.on("error", reject);
    req.end(body);
  });
