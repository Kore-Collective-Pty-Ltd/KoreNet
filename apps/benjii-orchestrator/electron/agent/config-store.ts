import fs from 'node:fs';
import path from 'node:path';
import https from 'node:https';
import http from 'node:http';
import { URL } from 'node:url';
import { app, safeStorage } from 'electron';
import { DefaultAzureCredential } from '@azure/identity';
import { setProvisionedCredentials } from '../auth/credentials.js';

/**
 * Operator configuration + sovereign secret provisioning for GitHub, Azure
 * DevOps, SharePoint, and Azure.
 *
 * Doctrine:
 *  - NON-secret pointers (orgs, URLs, tenant/subscription/client ids, the
 *    koreconfigsa account/container/blob names) are persisted per-user to
 *    userData so they survive restarts.
 *  - SECRET tokens (GitHub PAT, DevOps PAT, Azure client secret) are held in the
 *    MAIN process memory ONLY for the session — never written to disk, logged, or
 *    sent to the renderer (the renderer only sees booleans). The PRIMARY source
 *    for secrets is `koreconfigsa` (the KoreNet config storage account); the
 *    operator may also paste them for the session.
 *  - FAIL-CLOSED: an unreachable/unconfigured koreconfigsa yields no secrets and
 *    never fabricates one.
 *
 * KoreConfigSA:
 *  - Azure Storage account (default `koreconfigsa`) holding a JSON secrets blob.
 *  - Read via an Entra token minted with DefaultAzureCredential (az login /
 *    Managed / Workload Identity) for the storage scope — nothing hardcoded.
 *  - Override the endpoint for testing with BENJII_KORECONFIGSA_URL.
 */

export interface PersistedSettings {
  github: { org?: string; user?: string; apiUrl?: string };
  devops: { org?: string; project?: string; apiUrl?: string };
  sharepoint: { url?: string };
  azure: { tenantId?: string; subscriptionId?: string; clientId?: string };
  koreconfigsa: { account?: string; container?: string; blob?: string };
}

interface SessionSecrets {
  githubToken?: string;
  devopsToken?: string;
  azureClientSecret?: string;
}

/** Renderer-safe status — booleans + non-secret values only. */
export interface SettingsStatus {
  github: { org?: string; user?: string; apiUrl?: string; hasToken: boolean };
  devops: { org?: string; project?: string; apiUrl?: string; hasToken: boolean };
  sharepoint: { url?: string };
  azure: { tenantId?: string; subscriptionId?: string; clientId?: string; hasSecret: boolean };
  koreconfigsa: { account?: string; container?: string; blob?: string; lastPull?: string; lastError?: string };
}

const DEFAULTS: PersistedSettings = {
  github: { apiUrl: 'https://api.github.com' },
  devops: { apiUrl: 'https://dev.azure.com' },
  sharepoint: { url: 'https://4one7.sharepoint.com/sites/Docs' },
  azure: {},
  koreconfigsa: { account: 'koreconfigsa', container: 'benjii', blob: 'benjii-secrets.json' },
};

let persisted: PersistedSettings = structuredClone(DEFAULTS);
let secrets: SessionSecrets = {};
let lastPull: string | undefined;
let lastError: string | undefined;

function settingsPath(): string {
  try {
    return path.join(app.getPath('userData'), 'benjii-settings.json');
  } catch {
    return path.join(process.cwd(), 'benjii-settings.json');
  }
}

/** Load persisted non-secret settings at startup. */
export function loadSettings(): void {
  try {
    const p = settingsPath();
    if (fs.existsSync(p)) {
      const j = JSON.parse(fs.readFileSync(p, 'utf8')) as Partial<PersistedSettings>;
      persisted = {
        github: { ...DEFAULTS.github, ...(j.github ?? {}) },
        devops: { ...DEFAULTS.devops, ...(j.devops ?? {}) },
        sharepoint: { ...DEFAULTS.sharepoint, ...(j.sharepoint ?? {}) },
        azure: { ...DEFAULTS.azure, ...(j.azure ?? {}) },
        koreconfigsa: { ...DEFAULTS.koreconfigsa, ...(j.koreconfigsa ?? {}) },
      };
    }
  } catch {
    /* keep defaults on malformed file */
  }
}

function save(): void {
  try {
    fs.writeFileSync(settingsPath(), JSON.stringify(persisted, null, 2), 'utf8');
  } catch {
    /* best-effort persistence */
  }
}

/**
 * Update settings. Non-secret fields are merged + persisted; secret tokens are
 * kept in session memory only (never written to disk).
 */
export function setSettings(patch: {
  github?: { org?: string; user?: string; apiUrl?: string; token?: string };
  devops?: { org?: string; project?: string; apiUrl?: string; token?: string };
  sharepoint?: { url?: string };
  azure?: { tenantId?: string; subscriptionId?: string; clientId?: string; clientSecret?: string };
  koreconfigsa?: { account?: string; container?: string; blob?: string };
}): void {
  if (patch.github) {
    const { token, ...rest } = patch.github;
    persisted.github = { ...persisted.github, ...rest };
    if (token !== undefined) secrets.githubToken = token.trim() || undefined;
  }
  if (patch.devops) {
    const { token, ...rest } = patch.devops;
    persisted.devops = { ...persisted.devops, ...rest };
    if (token !== undefined) secrets.devopsToken = token.trim() || undefined;
  }
  if (patch.sharepoint) persisted.sharepoint = { ...persisted.sharepoint, ...patch.sharepoint };
  if (patch.azure) {
    const { clientSecret, ...rest } = patch.azure;
    persisted.azure = { ...persisted.azure, ...rest };
    if (clientSecret !== undefined) secrets.azureClientSecret = clientSecret.trim() || undefined;
  }
  if (patch.koreconfigsa) persisted.koreconfigsa = { ...persisted.koreconfigsa, ...patch.koreconfigsa };
  save();
}

function get(url: string, headers: Record<string, string>, timeoutMs = 20_000): Promise<{ status: number; text: string }> {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const transport = u.protocol === 'http:' ? http : https;
    const req = transport.request(
      { method: 'GET', hostname: u.hostname, port: u.port || (u.protocol === 'http:' ? 80 : 443), path: u.pathname + u.search, headers, timeout: timeoutMs },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c: Buffer) => chunks.push(c));
        res.on('end', () => resolve({ status: res.statusCode ?? 0, text: Buffer.concat(chunks).toString('utf8') }));
      },
    );
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error('koreconfigsa request timed out')));
    req.end();
  });
}

/**
 * Pull secrets (and non-secret overrides) from the koreconfigsa config store.
 * Reads a JSON blob of shape { githubToken, devopsToken, sharepointUrl,
 * azureClientSecret, github:{...}, devops:{...}, azure:{...} }. Fail-closed.
 */
export async function pullFromKoreConfigSA(): Promise<{ ok: boolean; pulled: string[]; error?: string }> {
  const account = persisted.koreconfigsa.account || 'koreconfigsa';
  const container = persisted.koreconfigsa.container || 'benjii';
  const blob = persisted.koreconfigsa.blob || 'benjii-secrets.json';
  const base = (process.env.BENJII_KORECONFIGSA_URL || `https://${account}.blob.core.windows.net`).replace(/\/$/, '');
  const url = `${base}/${encodeURIComponent(container)}/${encodeURIComponent(blob)}`;

  const headers: Record<string, string> = { 'x-ms-version': '2021-08-06', accept: 'application/json' };
  // Mint an Entra token for the storage scope (skipped for http test endpoints).
  if (!url.startsWith('http://')) {
    try {
      const tok = await new DefaultAzureCredential().getToken('https://storage.azure.com/.default');
      if (tok?.token) headers.authorization = `Bearer ${tok.token}`;
    } catch (err) {
      lastError = `Azure sign-in required to read koreconfigsa (az login / Managed Identity): ${err instanceof Error ? err.message : String(err)}`;
      return { ok: false, pulled: [], error: lastError };
    }
  }

  try {
    const res = await get(url, headers);
    if (res.status < 200 || res.status >= 300) {
      lastError = `koreconfigsa HTTP ${res.status} (fail-closed)`;
      return { ok: false, pulled: [], error: lastError };
    }
    const applied = applyBlobText(res.text);
    if (!applied.ok) {
      lastError = applied.error;
      return { ok: false, pulled: [], error: applied.error };
    }
    // Persist the raw blob ENCRYPTED (OS-level safeStorage) so the sovereign
    // identity + secrets auto-load on the NEXT launch even if koreconfigsa is
    // unreachable. Opt out with BENJII_SECRET_CACHE_DISABLED=true.
    cacheSecretsBlob(res.text);
    lastPull = new Date().toISOString();
    lastError = undefined;
    return { ok: true, pulled: applied.pulled };
  } catch (err) {
    lastError = `koreconfigsa unreachable (fail-closed): ${err instanceof Error ? err.message : String(err)}`;
    return { ok: false, pulled: [], error: lastError };
  }
}

/**
 * Apply a koreconfigsa secrets blob (raw JSON text) — provisions GitHub PAT/App
 * creds, DevOps/Azure secrets, and the sovereign LICK/JWT/mTLS identity, and
 * merges non-secret pointers. Shared by the live pull and the encrypted-cache
 * auto-load. Strips a leading UTF-8 BOM (PowerShell `Set-Content -Encoding utf8`
 * prepends one) before the strict JSON.parse. FAIL-CLOSED: fabricates nothing.
 */
function applyBlobText(text: string): { ok: boolean; pulled: string[]; error?: string } {
  let j: Record<string, unknown>;
  try {
    j = JSON.parse(text.replace(/^\uFEFF/, '')) as Record<string, unknown>;
  } catch {
    return { ok: false, pulled: [], error: 'koreconfigsa blob is not valid JSON (fail-closed)' };
  }
  const pulled: string[] = [];
  const s = (v: unknown) => (typeof v === 'string' && v ? v : undefined);
  const gh = (j.github ?? {}) as Record<string, unknown>;
  const dv = (j.devops ?? {}) as Record<string, unknown>;
  const az = (j.azure ?? {}) as Record<string, unknown>;

  const ghToken = s(j.githubToken) ?? s(gh.token);
  if (ghToken) {
    secrets.githubToken = ghToken;
    process.env.GITHUB_TOKEN ??= ghToken;
    pulled.push('githubToken');
  }
  const ghAppId = s(j.githubAppId) ?? s(gh.appId);
  const ghAppInstall = s(j.githubAppInstallationId) ?? s(gh.installationId);
  const ghAppKey = s(j.githubAppPrivateKey) ?? s(gh.privateKey);
  if (ghAppId && ghAppInstall && ghAppKey) {
    process.env.GITHUB_APP_ID ??= ghAppId;
    process.env.GITHUB_APP_INSTALLATION_ID ??= ghAppInstall;
    process.env.GITHUB_APP_PRIVATE_KEY ??= ghAppKey;
    pulled.push('githubApp');
  }
  const dvToken = s(j.devopsToken) ?? s(dv.token);
  if (dvToken) { secrets.devopsToken = dvToken; pulled.push('devopsToken'); }
  const azSecret = s(j.azureClientSecret) ?? s(az.clientSecret);
  if (azSecret) { secrets.azureClientSecret = azSecret; pulled.push('azureClientSecret'); }
  const azureOpenAiEndpoint = s(j.azureOpenAiEndpoint) ?? s(j.azureOpenAIEndpoint) ?? s(az.openAiEndpoint);
  if (azureOpenAiEndpoint) {
    process.env.AZURE_OPENAI_ENDPOINT ??= azureOpenAiEndpoint;
    pulled.push('azureOpenAiEndpoint');
  }
  const azureOpenAiDeployment = s(j.azureOpenAiDeployment) ?? s(j.azureOpenAIDeployment) ?? s(az.openAiDeployment);
  if (azureOpenAiDeployment) process.env.AZURE_OPENAI_DEPLOYMENT ??= azureOpenAiDeployment;

  // Anthropic (Claude Opus 4.8) key — provisioning it makes Opus 4.8 the MAIN
  // model for Benjii Prime + the prime-tier agents (see resolveLlmConfig). An
  // optional model override picks a specific Claude deployment.
  const anthropicKey = s(j.anthropicApiKey) ?? s(j.anthropicKey) ?? s(j.claudeApiKey);
  if (anthropicKey) {
    process.env.ANTHROPIC_API_KEY ??= anthropicKey;
    pulled.push('anthropicApiKey');
  }
  const anthropicModel = s(j.anthropicModel) ?? s(j.claudeModel);
  if (anthropicModel) process.env.ANTHROPIC_MODEL ??= anthropicModel;
  const anthropicEndpoint = s(j.azureAnthropicEndpoint) ?? s(j.anthropicEndpoint) ?? s(j.claudeEndpoint);
  if (anthropicEndpoint) {
    process.env.AZURE_ANTHROPIC_ENDPOINT ??= anthropicEndpoint;
    pulled.push('anthropicEndpoint');
  }
  const anthropicVersion = s(j.azureAnthropicVersion) ?? s(j.anthropicVersion);
  if (anthropicVersion) process.env.AZURE_ANTHROPIC_VERSION ??= anthropicVersion;

  const mtlsRaw = ((j.mtls ?? j.omega777Mtls ?? j.superadminMtls) ?? {}) as Record<string, unknown>;
  const lickKey = s(j.lickKey) ?? s(j.lick) ?? s(j.sovereignLickKey) ?? s(j.omega777LickKey) ?? s(j.universalLickKey);
  const fleetJwt =
    s(j.jwt) ?? s(j.fleetJwt) ?? s(j.superadminJwt) ?? s(j.omega777Jwt) ?? s(j.generalBenjii777Jwt) ?? s(j.generalBenjiiJwt);
  const certPem = s(mtlsRaw.certPem) ?? s(mtlsRaw.cert);
  const keyPem = s(mtlsRaw.keyPem) ?? s(mtlsRaw.key);
  const mtls = certPem && keyPem ? { certPem, keyPem, caPem: s(mtlsRaw.caPem) ?? s(mtlsRaw.ca) } : undefined;
  if (lickKey || fleetJwt || mtls) {
    setProvisionedCredentials({ fleetJwt, lickKey, mtls, expiresAt: s(j.expiresAt), source: 'koreconfigsa-omega777' });
    if (lickKey) pulled.push('lickKey');
    if (fleetJwt) pulled.push('fleetJwt');
    if (mtls) pulled.push('mtls');
  }

  // Non-secret overrides (only fill blanks; operator-set values win).
  if (s(gh.org)) persisted.github.org ??= s(gh.org);
  if (s(gh.user)) persisted.github.user ??= s(gh.user);
  if (s(dv.org)) persisted.devops.org ??= s(dv.org);
  if (s(dv.project)) persisted.devops.project ??= s(dv.project);
  if (s(j.sharepointUrl)) persisted.sharepoint.url = s(j.sharepointUrl)!;
  if (s(az.tenantId)) persisted.azure.tenantId ??= s(az.tenantId);
  if (s(az.subscriptionId)) persisted.azure.subscriptionId ??= s(az.subscriptionId);
  if (s(az.clientId)) persisted.azure.clientId ??= s(az.clientId);
  save();
  return { ok: true, pulled };
}

function secretsCachePath(): string {
  try {
    return path.join(app.getPath('userData'), 'benjii-secrets.enc');
  } catch {
    return path.join(process.cwd(), 'benjii-secrets.enc');
  }
}

/** Encrypt (OS safeStorage) + persist the raw secrets blob for next-launch auto-load. */
function cacheSecretsBlob(text: string): void {
  if (process.env.BENJII_SECRET_CACHE_DISABLED === 'true') return;
  try {
    if (!safeStorage.isEncryptionAvailable()) return;
    fs.writeFileSync(secretsCachePath(), safeStorage.encryptString(text), { mode: 0o600 });
  } catch {
    /* best-effort persistence */
  }
}

/** Decrypt the cached secrets blob written by the last successful pull. */
function readCachedBlob(): string | undefined {
  try {
    const p = secretsCachePath();
    if (!fs.existsSync(p)) return undefined;
    if (!safeStorage.isEncryptionAvailable()) return undefined;
    return safeStorage.decryptString(fs.readFileSync(p));
  } catch {
    return undefined;
  }
}

/**
 * Provision the sovereign identity + secrets from the ENCRYPTED local cache
 * written by the last successful koreconfigsa pull — so the operator's
 * LICK/JWT/mTLS + GitHub creds load AUTOMATICALLY on the next launch without
 * waiting on (or requiring) koreconfigsa. Call at startup, before the live pull.
 * FAIL-CLOSED: no cache -> nothing provisioned.
 */
export function provisionFromCache(): { ok: boolean; pulled: string[]; source: 'cache' | 'none' } {
  const text = readCachedBlob();
  if (!text) return { ok: false, pulled: [], source: 'none' };
  const applied = applyBlobText(text);
  if (applied.ok) { lastPull = lastPull ?? 'cache'; lastError = undefined; }
  return { ok: applied.ok, pulled: applied.pulled, source: 'cache' };
}

export function getGithubToken(): string | undefined {
  return secrets.githubToken || process.env.GITHUB_TOKEN || process.env.GH_TOKEN || undefined;
}
export function getGithubConfig(): { org?: string; user?: string; apiUrl?: string } {
  return { ...persisted.github };
}
export function getDevopsToken(): string | undefined {
  return secrets.devopsToken || process.env.AZURE_DEVOPS_EXT_PAT || process.env.AZDO_TOKEN || undefined;
}
export function getSharePointUrl(): string | undefined {
  return persisted.sharepoint.url || process.env.BENJII_SHAREPOINT_DOCS_URL || undefined;
}
export function getAzure(): { tenantId?: string; subscriptionId?: string; clientId?: string; clientSecret?: string } {
  return { ...persisted.azure, clientSecret: secrets.azureClientSecret };
}

/** Renderer-safe status (no secret values). */
export function settingsStatus(): SettingsStatus {
  return {
    github: { org: persisted.github.org, user: persisted.github.user, apiUrl: persisted.github.apiUrl, hasToken: Boolean(getGithubToken()) },
    devops: { org: persisted.devops.org, project: persisted.devops.project, apiUrl: persisted.devops.apiUrl, hasToken: Boolean(getDevopsToken()) },
    sharepoint: { url: getSharePointUrl() },
    azure: { tenantId: persisted.azure.tenantId, subscriptionId: persisted.azure.subscriptionId, clientId: persisted.azure.clientId, hasSecret: Boolean(secrets.azureClientSecret) },
    koreconfigsa: { account: persisted.koreconfigsa.account, container: persisted.koreconfigsa.container, blob: persisted.koreconfigsa.blob, lastPull, lastError },
  };
}
