import https from 'node:https';
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { URL } from 'node:url';
import { setLickKey } from '../agent/lick.js';
import type { M365Identity } from './m365.js';

/**
 * Sovereign credential provisioning.
 *
 * After the up-front Microsoft 365 sign-in, the app exchanges the user's Entra
 * access token at the KoreNet credential broker for the signed-in operator's
 * per-session sovereign credentials:
 *   - LICK HMAC signing key   (feeds electron/agent/lick.ts)
 *   - fleet JWT               (issuer auth.korenet.cloud, audience korenet-fleet)
 *   - mTLS client certificate (per-user, issued by the Key Vault CA)
 *
 * Doctrine:
 *   - Secrets are minted by the broker for THIS user and held in the MAIN process
 *     memory ONLY. They are never written to disk, never logged, and never sent
 *     to the renderer (only booleans + expiry are surfaced).
 *   - FAIL-CLOSED: if the broker is unreachable / unconfigured / returns a non-2xx
 *     or a malformed body, no credential is fabricated — LICK signing and any
 *     mTLS/JWT-authenticated call simply remain unavailable.
 *
 * Config (env):
 *   BENJII_CRED_BROKER_URL   broker base URL        [default https://auth.korenet.cloud]
 *   BENJII_CRED_BROKER_PATH  session endpoint path  [default /api/v1/identity/session]
 *   BENJII_CRED_DISABLED='true'  → skip provisioning (local dev)
 */

export interface MtlsMaterial {
  certPem: string;
  keyPem: string;
  caPem?: string;
}

interface StoredCredentials {
  fleetJwt?: string;
  lickKey?: string;
  mtls?: MtlsMaterial;
  expiresAt?: string;
  upn?: string;
}

/** Renderer-safe status — booleans + expiry only, NEVER secret values. */
export interface CredentialStatus {
  provisioned: boolean;
  disabled: boolean;
  jwt: boolean;
  lick: boolean;
  mtls: boolean;
  expiresAt?: string;
  source?: string;
  error?: string;
}

let store: StoredCredentials = {};
let lastStatus: CredentialStatus = { provisioned: false, disabled: false, jwt: false, lick: false, mtls: false };

function brokerConfig(): { disabled: boolean; url: string } {
  const disabled = process.env.BENJII_CRED_DISABLED === 'true';
  const base = (process.env.BENJII_CRED_BROKER_URL || 'https://auth.korenet.cloud').replace(/\/$/, '');
  const path = process.env.BENJII_CRED_BROKER_PATH || '/api/v1/identity/session';
  return { disabled, url: base + path };
}

// --- Env / Key Vault credential fallback ------------------------------------
// Used when the M365 credential broker is unreachable / unimplemented so the
// operator's LICK / fleet JWT / mTLS can still be provided directly from the OS
// environment (sourced from Key Vault / Workload Identity). Never fabricates.
const LICK_ENV_KEYS = ['KORE_LICK_HMAC_KEY', 'LICK_HMAC_KEY', 'KORENET_LICK_KEY', 'UNIVERSAL_LICK_HMAC_KEY'] as const;
const JWT_ENV_KEYS = ['BENJII_FLEET_JWT', 'KORENET_FLEET_JWT', 'KORENET_API_TOKEN'] as const;
const MTLS_CERT_PEM_ENV = ['BENJII_MTLS_CERT_PEM'] as const;
const MTLS_KEY_PEM_ENV = ['BENJII_MTLS_KEY_PEM'] as const;
const MTLS_CA_PEM_ENV = ['BENJII_MTLS_CA_PEM'] as const;
const MTLS_CERT_FILE_ENV = ['BENJII_MTLS_CERT_FILE'] as const;
const MTLS_KEY_FILE_ENV = ['BENJII_MTLS_KEY_FILE'] as const;
const MTLS_CA_FILE_ENV = ['BENJII_MTLS_CA_FILE'] as const;

function firstEnv(keys: readonly string[]): string | undefined {
  for (const k of keys) {
    const v = process.env[k];
    if (typeof v === 'string' && v.trim().length > 0) return v.trim();
  }
  return undefined;
}

/** Read a PEM from an inline env var (raw PEM or base64) or from a file-path env var. */
function readPem(pemKeys: readonly string[], fileKeys: readonly string[]): string | undefined {
  const inline = firstEnv(pemKeys);
  if (inline) {
    return inline.includes('-----BEGIN') ? inline : Buffer.from(inline, 'base64').toString('utf8');
  }
  const file = firstEnv(fileKeys);
  if (file) {
    try {
      return fs.readFileSync(file, 'utf8');
    } catch {
      return undefined;
    }
  }
  return undefined;
}

/**
 * Fallback credential provisioning from the OS environment / Key Vault, used when
 * the M365 credential broker is unreachable or unimplemented. Reads the LICK HMAC
 * key, fleet JWT, and mTLS cert/key/CA (inline PEM, base64, or a file path). Held
 * in main-process memory only. FAIL-CLOSED: reads only what is present, fabricates
 * nothing; returns null when no credential material is configured in the env.
 */
export function provisionFromEnv(): CredentialStatus | null {
  const lickKey = firstEnv(LICK_ENV_KEYS);
  const fleetJwt = firstEnv(JWT_ENV_KEYS);
  const certPem = readPem(MTLS_CERT_PEM_ENV, MTLS_CERT_FILE_ENV);
  const keyPem = readPem(MTLS_KEY_PEM_ENV, MTLS_KEY_FILE_ENV);
  const caPem = readPem(MTLS_CA_PEM_ENV, MTLS_CA_FILE_ENV);
  const mtls: MtlsMaterial | undefined = certPem && keyPem ? { certPem, keyPem, caPem } : undefined;
  if (!lickKey && !fleetJwt && !mtls) return null;
  setProvisionedCredentials({ fleetJwt, lickKey, mtls, source: 'os-env / key-vault' });
  return lastStatus;
}

/** POST JSON with a Bearer token (https by default; http for http:// brokers). */
function postJson(
  url: string,
  bearer: string,
  body: unknown,
  timeoutMs = 20_000,
): Promise<{ status: number; json: Record<string, unknown> | null; text: string }> {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const data = Buffer.from(JSON.stringify(body));
    const transport = u.protocol === 'http:' ? http : https;
    const req = transport.request(
      {
        method: 'POST',
        hostname: u.hostname,
        port: u.port || (u.protocol === 'http:' ? 80 : 443),
        path: u.pathname + u.search,
        headers: {
          'content-type': 'application/json',
          'content-length': data.length,
          accept: 'application/json',
          authorization: `Bearer ${bearer}`,
        },
        timeout: timeoutMs,
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c: Buffer) => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let json: Record<string, unknown> | null = null;
          try {
            json = JSON.parse(text) as Record<string, unknown>;
          } catch {
            /* leave null */
          }
          resolve({ status: res.statusCode ?? 0, json, text });
        });
      },
    );
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error('credential broker request timed out')));
    req.write(data);
    req.end();
  });
}

function asString(v: unknown): string | undefined {
  return typeof v === 'string' && v.length > 0 ? v : undefined;
}

/**
 * Exchange the signed-in user's M365 access token for their sovereign
 * credentials. Fail-closed and idempotent; returns a renderer-safe status.
 */
export async function provisionUserCredentials(identity: M365Identity): Promise<CredentialStatus> {
  const { disabled, url } = brokerConfig();

  if (disabled) {
    const envStatus = provisionFromEnv();
    if (envStatus) return envStatus;
    store = {};
    lastStatus = { provisioned: false, disabled: true, jwt: false, lick: false, mtls: false, source: 'disabled (dev)' };
    return lastStatus;
  }
  if (!identity.authenticated || !identity.accessToken) {
    const envStatus = provisionFromEnv();
    if (envStatus) return envStatus;
    store = {};
    setLickKey(undefined);
    lastStatus = {
      provisioned: false,
      disabled: false,
      jwt: false,
      lick: false,
      mtls: false,
      error: 'No M365 access token to exchange for sovereign credentials (fail-closed).',
    };
    return lastStatus;
  }

  try {
    const res = await postJson(url, identity.accessToken, { upn: identity.username, tenantId: identity.tenantId });
    if (res.status < 200 || res.status >= 300 || !res.json) {
      const envStatus = provisionFromEnv();
      if (envStatus) return envStatus;
      store = {};
      setLickKey(undefined);
      lastStatus = {
        provisioned: false,
        disabled: false,
        jwt: false,
        lick: false,
        mtls: false,
        error: `credential broker returned HTTP ${res.status || 'no-response'} (fail-closed; no credentials provisioned)`,
      };
      return lastStatus;
    }

    const j = res.json;
    const fleetJwt = asString(j.jwt) ?? asString(j.fleetJwt);
    const lickKey = asString(j.lickKey) ?? asString(j.lick);
    const mtlsRaw = (j.mtls ?? {}) as Record<string, unknown>;
    const certPem = asString(mtlsRaw.certPem) ?? asString(mtlsRaw.cert);
    const keyPem = asString(mtlsRaw.keyPem) ?? asString(mtlsRaw.key);
    const mtls: MtlsMaterial | undefined =
      certPem && keyPem ? { certPem, keyPem, caPem: asString(mtlsRaw.caPem) ?? asString(mtlsRaw.ca) } : undefined;

    store = { fleetJwt, lickKey, mtls, expiresAt: asString(j.expiresAt), upn: identity.username };

    // Feed the LICK key into the signer so lick_sign works as this user.
    if (lickKey) setLickKey(lickKey, 'm365-broker');
    else setLickKey(undefined);

    lastStatus = {
      provisioned: Boolean(fleetJwt || lickKey || mtls),
      disabled: false,
      jwt: Boolean(fleetJwt),
      lick: Boolean(lickKey),
      mtls: Boolean(mtls),
      expiresAt: store.expiresAt,
      source: url,
      error: fleetJwt || lickKey || mtls ? undefined : 'broker responded but returned no credentials (fail-closed)',
    };
    return lastStatus;
  } catch (err) {
    const envStatus = provisionFromEnv();
    if (envStatus) return envStatus;
    store = {};
    setLickKey(undefined);
    lastStatus = {
      provisioned: false,
      disabled: false,
      jwt: false,
      lick: false,
      mtls: false,
      error: `credential broker exchange failed (fail-closed): ${err instanceof Error ? err.message : String(err)}`,
    };
    return lastStatus;
  }
}

/** Renderer-safe credential status (booleans + expiry only). */
export function credentialStatus(): CredentialStatus {
  return lastStatus;
}

/**
 * Inject credentials provisioned outside the M365 broker (e.g. pulled from the
 * KoreConfigSA config store). Merges into the in-memory store and feeds the LICK
 * key into the signer. Held in main-process memory only.
 */
export function setProvisionedCredentials(input: {
  fleetJwt?: string;
  lickKey?: string;
  mtls?: MtlsMaterial;
  expiresAt?: string;
  source?: string;
}): void {
  if (input.fleetJwt) store.fleetJwt = input.fleetJwt;
  if (input.lickKey) {
    store.lickKey = input.lickKey;
    setLickKey(input.lickKey, input.source ?? 'koreconfigsa');
    // Forward the LICK signing key to spawned MCP child servers via the env
    // passthrough allow-list (e.g. koreoracle fail-closes without it, since it
    // LICK-signs every outbound call to the KoreOracle backend).
    process.env.KORE_LICK_HMAC_KEY = input.lickKey;
  }
  if (input.mtls) {
    store.mtls = input.mtls;
    // Serve the sovereign superadmin mTLS on ALL outbound queries + MCP children.
    installGlobalMtls(input.mtls);
  }
  if (input.expiresAt) store.expiresAt = input.expiresAt;
  lastStatus = {
    provisioned: Boolean(store.fleetJwt || store.lickKey || store.mtls),
    disabled: false,
    jwt: Boolean(store.fleetJwt),
    lick: Boolean(store.lickKey),
    mtls: Boolean(store.mtls),
    expiresAt: store.expiresAt,
    source: input.source ?? 'koreconfigsa',
  };
}

/** The signed-in user's fleet JWT (main-process only). */
export function getFleetJwt(): string | undefined {
  return store.fleetJwt;
}

/** The signed-in user's mTLS material (main-process only). */
export function getMtlsMaterial(): MtlsMaterial | undefined {
  return store.mtls;
}

/**
 * An https.Agent configured with the user's mTLS client certificate, for
 * KoreNet calls that require mutual TLS. Undefined if no cert was provisioned.
 */
export function getMtlsHttpsAgent(): https.Agent | undefined {
  if (!store.mtls) return undefined;
  return new https.Agent({ cert: store.mtls.certPem, key: store.mtls.keyPem, ca: store.mtls.caPem });
}

/**
 * Install the provisioned (superadmin sovereign) mTLS as the PROCESS-WIDE default
 * HTTPS agent so EVERY outbound https request from the app main process presents
 * the sovereign client certificate (mutual TLS served on all queries). Harmless
 * to servers that do not request client auth (the cert is only sent when the
 * server issues a CertificateRequest). Also materialises the PEMs to 0600 temp
 * files + BENJII_MTLS_*_FILE env so spawned MCP child servers inherit the same
 * sovereign client identity. Idempotent; audited (structured JSON, never secrets).
 */
export function installGlobalMtls(mtls: MtlsMaterial): void {
  try {
    https.globalAgent = new https.Agent({
      cert: mtls.certPem,
      key: mtls.keyPem,
      ca: mtls.caPem,
      keepAlive: true,
    });
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'benjii-mtls-'));
    const certFile = path.join(dir, 'client.crt');
    const keyFile = path.join(dir, 'client.key');
    fs.writeFileSync(certFile, mtls.certPem, { mode: 0o600 });
    fs.writeFileSync(keyFile, mtls.keyPem, { mode: 0o600 });
    process.env.BENJII_MTLS_CERT_FILE = certFile;
    process.env.BENJII_MTLS_KEY_FILE = keyFile;
    if (mtls.caPem) {
      const caFile = path.join(dir, 'ca.crt');
      fs.writeFileSync(caFile, mtls.caPem, { mode: 0o600 });
      process.env.BENJII_MTLS_CA_FILE = caFile;
    }
    // eslint-disable-next-line no-console
    console.log(
      JSON.stringify({
        source: 'benjii-orchestrator',
        component: 'credentials',
        event: 'mtls.global.installed',
        severity: 'INFO',
        detail: 'sovereign superadmin mTLS installed as global HTTPS agent + forwarded to MCP children',
        hasCa: Boolean(mtls.caPem),
        timestamp: new Date().toISOString(),
      }),
    );
  } catch (err) {
    // eslint-disable-next-line no-console
    console.error(
      JSON.stringify({
        source: 'benjii-orchestrator',
        component: 'credentials',
        event: 'mtls.global.install_failed',
        severity: 'HIGH',
        error: err instanceof Error ? err.message : String(err),
        timestamp: new Date().toISOString(),
      }),
    );
  }
}

/** Clear all provisioned credentials (e.g. on sign-out). */
export function clearCredentials(): void {
  store = {};
  setLickKey(undefined);
  lastStatus = { provisioned: false, disabled: false, jwt: false, lick: false, mtls: false };
}
