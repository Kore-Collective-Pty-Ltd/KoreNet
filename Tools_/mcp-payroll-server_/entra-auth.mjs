/**
 * Entra OAuth (device-code) bearer resolution for the payroll connector.
 *
 * Same contract as korenet-plugin-v2 servers/lib/entra-auth.mjs: the
 * signed-in Entra user IS the access level — the CRM API validates the JWT.
 * Resolution: PAYROLL_API_TOKEN/CRM_API_TOKEN static override -> Entra
 * device-code flow -> '' (CRM calls then fail closed on CRM_AUTH_REQUIRED
 * or 401 upstream). Prompts go to stderr; this server is stdio JSON-RPC.
 */

import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

const TENANT_ID = process.env.KORENET_ENTRA_TENANT_ID ?? 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const CLIENT_ID = process.env.KORENET_ENTRA_CLIENT_ID ?? 'b145aae8-d696-45db-b2f3-edb06cf75c32';
const SCOPE = process.env.KORENET_ENTRA_SCOPE
  ?? `api://${CLIENT_ID}/KoreNet.Read api://${CLIENT_ID}/KoreNet.Write offline_access`;

const log = (m) => process.stderr.write(`[payroll-entra] ${m}\n`);

function cachePath() {
  const key = createHash('sha256').update(`payroll|${TENANT_ID}|${CLIENT_ID}|${SCOPE}`).digest('hex').slice(0, 16);
  return join(homedir(), '.korenet', `entra-cache-${key}.json`);
}

function loadCache() {
  try { return JSON.parse(readFileSync(cachePath(), 'utf8')); } catch { return null; }
}

function saveCache(data) {
  try {
    mkdirSync(join(homedir(), '.korenet'), { recursive: true });
    writeFileSync(cachePath(), JSON.stringify(data, null, 2), { mode: 0o600 });
  } catch (e) { log(`cache write failed: ${e.message}`); }
}

async function tokenRequest(grant) {
  const res = await fetch(`https://login.microsoftonline.com/${TENANT_ID}/oauth2/v2.0/token`, {
    method: 'POST',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ client_id: CLIENT_ID, ...grant }).toString(),
    signal: AbortSignal.timeout(30_000),
  });
  return res.json();
}

async function deviceCodeFlow() {
  const dcRes = await fetch(`https://login.microsoftonline.com/${TENANT_ID}/oauth2/v2.0/devicecode`, {
    method: 'POST',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ client_id: CLIENT_ID, scope: SCOPE }).toString(),
    signal: AbortSignal.timeout(30_000),
  });
  const dc = await dcRes.json();
  if (!dc.device_code) throw new Error(`device code request failed: ${dc.error_description ?? dc.error ?? dcRes.status}`);
  log(`Entra sign-in required: open ${dc.verification_uri} and enter code ${dc.user_code}`);
  const deadline = Date.now() + (dc.expires_in ?? 900) * 1000;
  const interval = Math.max(5, dc.interval ?? 5);
  while (Date.now() < deadline) {
    await new Promise((r) => setTimeout(r, interval * 1000));
    const t = await tokenRequest({ grant_type: 'urn:ietf:params:oauth:grant-type:device_code', device_code: dc.device_code });
    if (t.access_token) {
      if (t.refresh_token) saveCache({ refresh_token: t.refresh_token, scope: SCOPE });
      return t.access_token;
    }
    if (t.error === 'authorization_pending') continue;
    if (t.error === 'slow_down') { await new Promise((r) => setTimeout(r, 5000)); continue; }
    throw new Error(`device flow failed: ${t.error_description ?? t.error}`);
  }
  throw new Error('device code expired before authorization');
}

let cachedToken = null;
let tokenPromise = null;
let flowFailed = false;

export async function payrollBearer() {
  const staticTok = process.env.PAYROLL_API_TOKEN || process.env.CRM_API_TOKEN;
  if (staticTok) return staticTok;
  // One interactive prompt per process — a declined/expired device flow must
  // not hang every subsequent tool call.
  if (flowFailed) return '';
  if (cachedToken) return cachedToken;
  if (!tokenPromise) {
    tokenPromise = (async () => {
      const cache = loadCache();
      if (cache?.refresh_token) {
        try {
          const t = await tokenRequest({ grant_type: 'refresh_token', refresh_token: cache.refresh_token, scope: SCOPE });
          if (t.access_token) {
            saveCache({ refresh_token: t.refresh_token ?? cache.refresh_token, scope: SCOPE });
            cachedToken = t.access_token;
            return cachedToken;
          }
        } catch (e) { log(`refresh failed, falling back to device flow: ${e.message}`); }
      }
      cachedToken = await deviceCodeFlow();
      return cachedToken;
    })().catch((e) => {
      flowFailed = true;
      log(`Entra sign-in unavailable: ${e.message} — continuing without bearer`);
      return '';
    }).finally(() => { tokenPromise = null; });
  }
  return tokenPromise;
}

