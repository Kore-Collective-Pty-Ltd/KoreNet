/**
 * Production entrypoint — wires the control plane from environment configuration
 * using the REAL adapters (Service Bus, MCP, VectorMesh, Key Vault, JWT) and
 * starts the HTTP host. Fail-closed: a missing required environment variable
 * throws at boot rather than starting a mis-wired plane.
 *
 * All endpoints/namespaces come from env; all secrets (LICK HMAC keys, JWT
 * signing keys) come from Key Vault via Workload Identity — never inline.
 */

import { readFileSync } from "node:fs";

import { createControlPlane } from "../composition/controlPlane";
import { createServer } from "./httpServer";
import { AgentStatusService } from "../application/services/agentStatusService";
import { AuditPublisher } from "../infrastructure/audit/auditPublisher";
import { HttpAgentInvoker } from "../infrastructure/agents/httpAgentInvoker";
import { HttpHeartbeatSource } from "../infrastructure/agents/httpHeartbeatSource";
import { ServiceBusEventPublisher } from "../infrastructure/eventbus/serviceBusEventBus";
import { FabricProxyWriteClient, PostgresMcpReadClient } from "../infrastructure/mcpClients";
import { VectorMeshMemoryClient } from "../infrastructure/memory/vectorMeshMemoryClient";
import {
  JsonFleetRegistry,
  agentDescriptorsFromRegistry,
  type RegistryDoc,
} from "../infrastructure/fleet/jsonFleetRegistry";
import { JsonLogger } from "../infrastructure/logging/jsonLogger";
import { KeyVaultSecretProvider, CachingSecretProvider } from "../infrastructure/secrets/keyVaultSecretProvider";
import { JwksKeyResolver } from "../infrastructure/auth/jwksKeyResolver";
import { LickSigner } from "../security/lickSigner";
import { JwtVerifier } from "../security/jwtVerifier";
import { MultiIssuerJwtVerifier } from "../security/multiIssuerJwtVerifier";
import type { IntentResolver } from "../interfaces/controlPlaneRouter";
import type { JwtVerifierPort } from "../core/ports";
import type {
  Region,
  ResidencyRule,
} from "../sovereignty/policies/dataResidencyPolicyEngine";
import type { Dependency } from "../governance/thirdPartyDependencyRegistry";
import type { CriticalOperation } from "../governance/criticalOperationMapService";

function required(name: string): string {
  const value = (process.env[name] ?? "").trim();
  if (!value) throw new Error(`missing required env var ${name}`);
  return value;
}

/**
 * Optional JSON config loader. Returns `undefined` when the env var is unset
 * (fail-closed: the module then falls back to its deny-by-default / empty
 * inventory). A configured-but-unreadable/invalid file throws at boot rather
 * than silently starting with missing governance data.
 */
function optionalJsonFile<T>(envVar: string): T | undefined {
  const path = (process.env[envVar] ?? "").trim();
  if (!path) return undefined;
  return JSON.parse(readFileSync(path, "utf8")) as T;
}

export function bootstrap(): void {
  const clock = { nowIso: () => new Date().toISOString() };
  const logger = new JsonLogger("benjii-controlplane", clock);

  const port = Number(process.env["PORT"] ?? "8080");
  const namespace = required("SERVICE_BUS_NAMESPACE_FQDN");
  const keyVaultUrl = required("KEY_VAULT_URL");
  const jwtIssuer = required("JWT_ISSUER");
  const jwtAudience = required("JWT_AUDIENCE");
  const fabricProxyUrl = required("FABRIC_PROXY_URL");
  const heartbeatBaseUrl = required("FLEET_HEARTBEAT_BASE_URL");
  const registryPath = required("FLEET_REGISTRY_PATH");
  const enforceAuth = (process.env["ENFORCE_AUTH"] ?? "true").toLowerCase() !== "false";

  const secrets = new CachingSecretProvider(new KeyVaultSecretProvider(keyVaultUrl));
  const jwtToken = async (): Promise<string> => required("CONTROL_PLANE_JWT");

  // Fleet registry from the generated JSON (agents.yaml -> fleet-registry.json).
  const registryDoc = JSON.parse(readFileSync(registryPath, "utf8")) as RegistryDoc;
  const descriptors = agentDescriptorsFromRegistry(registryDoc);
  const endpointById = new Map(descriptors.map((d) => [d.agentId, d.endpointRef]));
  const fleet = new JsonFleetRegistry(descriptors);

  const bus = new ServiceBusEventPublisher({ fullyQualifiedNamespace: namespace }, logger);

  // Key Vault secret-name templates. Defaults match the KoreNet koreconfigsa
  // naming (`fleet-<agent>-lick-hmac-key`); override via env for other vaults.
  const lickKeyPrefix = process.env["LICK_KEY_SECRET_PREFIX"] ?? "fleet-";
  const lickKeySuffix = process.env["LICK_KEY_SECRET_SUFFIX"] ?? "-lick-hmac-key";

  const signer = new LickSigner(clock, {
    keyResolver: async (agentId) =>
      Buffer.from(
        await secrets.get(`${lickKeyPrefix}${agentId}${lickKeySuffix}`),
        "utf8",
      ),
  });

  // JWT signing-key resolution. Default: Entra JWKS (public keys discovered from
  // the issuer, or an explicit JWT_JWKS_URI) — no secret material needed. Set
  // JWT_KEY_SOURCE=keyvault to instead read `jwt-signing-public-<kid>` secrets.
  const jwtKeySource = (process.env["JWT_KEY_SOURCE"] ?? "jwks").toLowerCase();
  let jwtKeyResolver: (kid: string) => Promise<string>;
  if (jwtKeySource === "keyvault") {
    const jwtKeyPrefix = process.env["JWT_PUBLIC_KEY_SECRET_PREFIX"] ?? "jwt-signing-public-";
    jwtKeyResolver = (kid) => secrets.get(`${jwtKeyPrefix}${kid}`);
  } else {
    const jwks = new JwksKeyResolver({
      issuer: jwtIssuer,
      jwksUri: process.env["JWT_JWKS_URI"]?.trim() || undefined,
    });
    jwtKeyResolver = (kid) => jwks.resolve(kid);
  }

  // Allowed JWT algorithms. Default: RS256 only (doctrine target). HS256 is an
  // explicit opt-in for interop with the current KoreNet HS256 token scheme; its
  // shared secret is read from Key Vault (JWT_HMAC_SECRET_NAME, default
  // JWT-SECRET-KEY) via Workload Identity — never inline.
  const jwtAlgorithms = (process.env["JWT_ALGORITHMS"] ?? "RS256")
    .split(",")
    .map((a) => a.trim().toUpperCase())
    .filter(Boolean);
  const hmacSecretName = process.env["JWT_HMAC_SECRET_NAME"] ?? "JWT-SECRET-KEY";
  const hmacKeyResolver = jwtAlgorithms.includes("HS256")
    ? async (): Promise<Buffer> => Buffer.from(await secrets.get(hmacSecretName), "utf8")
    : undefined;

  const jwt = new JwtVerifier(clock, {
    issuer: jwtIssuer,
    audience: jwtAudience,
    keyResolver: jwtKeyResolver,
    algorithms: jwtAlgorithms,
    ...(hmacKeyResolver ? { hmacKeyResolver } : {}),
  });

  // Optional second issuer: Entra ID (RS256 via JWKS, no secret material).
  // When JWT_ENTRA_ISSUER is set, interactive users signed in through the
  // connected M365/Entra login can call the control plane with their own
  // token — the Entra `scp`/`roles` claims carry the access level. The
  // legacy KoreNet issuer stays accepted for service-to-service callers.
  // Set JWT_ENTRA_DISABLED=true to turn the Entra leg off.
  const entraIssuer = (process.env["JWT_ENTRA_ISSUER"] ?? "").trim();
  const entraDisabled = (process.env["JWT_ENTRA_DISABLED"] ?? "")
    .trim()
    .toLowerCase() === "true";
  let effectiveJwt: JwtVerifierPort = jwt;
  if (entraIssuer && !entraDisabled) {
    const entraAudience = required("JWT_ENTRA_AUDIENCE");
    const entraJwks = new JwksKeyResolver({
      issuer: entraIssuer,
      jwksUri: process.env["JWT_ENTRA_JWKS_URI"]?.trim() || undefined,
    });
    const entraJwt = new JwtVerifier(clock, {
      issuer: entraIssuer,
      audience: entraAudience,
      keyResolver: (kid) => entraJwks.resolve(kid),
      algorithms: ["RS256"],
    });
    effectiveJwt = new MultiIssuerJwtVerifier([entraJwt, jwt]);
    logger.info("benjii control-plane: Entra JWT issuer enabled", {
      issuer: entraIssuer,
    });
  }

  const status = new AgentStatusService(
    new HttpHeartbeatSource({ baseUrl: heartbeatBaseUrl, tokenProvider: jwtToken }),
    clock,
  );
  const invoker = new HttpAgentInvoker({
    resolveEndpoint: (id) => endpointById.get(id),
    tokenProvider: jwtToken,
  });
  const fabric = new FabricProxyWriteClient({ url: fabricProxyUrl, tokenProvider: jwtToken });
  const audit = new AuditPublisher(bus, clock, logger);

  // Optional read-only data client (postgres-mcp) for the compliance
  // evidence-pack service. Absent => evidence packs are fail-closed
  // (READ_NOT_CONFIGURED) rather than silently generated from empty data.
  const postgresMcpUrl = (process.env["POSTGRES_MCP_URL"] ?? "").trim();
  const read = postgresMcpUrl
    ? new PostgresMcpReadClient({ url: postgresMcpUrl, tokenProvider: jwtToken })
    : undefined;

  // Optional governance inventories (sovereignty / third-party / critical ops).
  // Each falls back to its fail-closed default (deny-by-default / empty) when
  // the corresponding config path is unset.
  const residencyRules = optionalJsonFile<readonly ResidencyRule[]>("RESIDENCY_RULES_PATH");
  const dependencies = optionalJsonFile<readonly Dependency[]>("THIRD_PARTY_DEPENDENCIES_PATH");
  const criticalOperations = optionalJsonFile<readonly CriticalOperation[]>(
    "CRITICAL_OPERATIONS_PATH",
  );
  const homeRegions = (process.env["HOME_REGIONS"] ?? "")
    .split(",")
    .map((r) => r.trim())
    .filter(Boolean) as Region[];
  const evidenceSignerAgentId = (process.env["EVIDENCE_SIGNER_AGENT_ID"] ?? "").trim();

  // VectorMesh unified-memory client fronting the live benjii-prime
  // /api/v1/mesh surface. Defaults to the in-cluster benjii-prime service so
  // unified memory awareness is active in production out of the box; override
  // with MEMORY_BASE_URL. Absent/unreachable => composition falls back to the
  // fail-closed no-op memory port (never fabricates recalled records).
  const memoryBaseUrl = (
    process.env["MEMORY_BASE_URL"] ?? "http://benjii-prime.default.svc.cluster.local"
  ).trim();
  // Memory (VectorMesh) uses a SOFT token provider: when CONTROL_PLANE_JWT is
  // absent the client sends no bearer and lets benjii-prime decide (in-cluster
  // trust). A missing token must degrade unified-memory recall to fail-closed
  // (empty) rather than crash the host — unlike the hard `jwtToken` used for
  // privileged invoke/write/fabric paths.
  const memoryToken = async (): Promise<string> =>
    (process.env["CONTROL_PLANE_JWT"] ?? "").trim();
  const memory = memoryBaseUrl
    ? new VectorMeshMemoryClient({ baseUrl: memoryBaseUrl, tokenProvider: memoryToken })
    : undefined;

  const intents: IntentResolver = {
    resolve: (intent) => {
      for (const d of descriptors) {
        const cap = d.capabilities.find((c) => c.name === intent);
        if (cap) return { capability: cap.name, domain: cap.domains[0] ?? "general" };
      }
      return undefined;
    },
  };

  const cp = createControlPlane({
    bus,
    fleet,
    status,
    invoker,
    intents,
    signer,
    fabric,
    audit,
    clock,
    logger,
    jwt: effectiveJwt,
    enforceAuth,
    source: "benjii-controlplane",
    ...(read ? { read } : {}),
    ...(memory ? { memory } : {}),
    ...(residencyRules ? { residencyRules } : {}),
    ...(dependencies ? { dependencies } : {}),
    ...(criticalOperations ? { criticalOperations } : {}),
    ...(homeRegions.length > 0 ? { homeRegions } : {}),
    ...(evidenceSignerAgentId ? { evidenceSignerAgentId } : {}),
  });

  createServer(cp, { port });
  logger.info("benjii control-plane host started", { port, enforceAuth });
}

if (require.main === module) {
  bootstrap();
}
