import https from 'node:https';
import { URL } from 'node:url';
import { DefaultAzureCredential } from '@azure/identity';

/**
 * Read-only Azure Resource Manager + Key Vault access for Benjii Prime.
 *
 * Authenticated with DefaultAzureCredential (az login / Managed Identity /
 * Workload Identity) — nothing hardcoded. All operations here are READ-only
 * except keyVaultGetSecret (which returns a secret value and is operator-gated
 * at the tool layer). FAIL-CLOSED: no credential / non-2xx yields an explicit
 * error, never a fabricated result.
 */

const ARM = 'https://management.azure.com';
const ARM_SCOPE = 'https://management.azure.com/.default';
const KV_SCOPE = 'https://vault.azure.net/.default';

let cred: DefaultAzureCredential | undefined;
function credential(): DefaultAzureCredential {
  return (cred ??= new DefaultAzureCredential());
}

async function token(scope: string): Promise<string> {
  const t = await credential().getToken(scope);
  if (!t?.token) {
    throw new Error('No Azure token — sign in with `az login`, or run under a Managed/Workload Identity.');
  }
  return t.token;
}

function getJson(url: string, bearer: string, timeoutMs = 25_000): Promise<{ status: number; json: unknown; text: string }> {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const req = https.request(
      {
        method: 'GET',
        hostname: u.hostname,
        port: u.port || 443,
        path: u.pathname + u.search,
        headers: { authorization: `Bearer ${bearer}`, accept: 'application/json' },
        timeout: timeoutMs,
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c: Buffer) => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let json: unknown = null;
          try {
            json = text ? JSON.parse(text) : null;
          } catch {
            /* leave null */
          }
          resolve({ status: res.statusCode ?? 0, json, text });
        });
      },
    );
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error('Azure request timed out')));
    req.end();
  });
}

export interface AzureResult {
  ok: boolean;
  data?: unknown;
  error?: string;
}

/** Read-only ARM GET (e.g. /subscriptions?api-version=2022-12-01). */
export async function azureArmGet(pathOrUrl: string): Promise<AzureResult> {
  try {
    const tok = await token(ARM_SCOPE);
    const url = pathOrUrl.startsWith('http') ? pathOrUrl : `${ARM}${pathOrUrl.startsWith('/') ? '' : '/'}${pathOrUrl}`;
    const res = await getJson(url, tok);
    if (res.status < 200 || res.status >= 300) return { ok: false, error: `ARM HTTP ${res.status}: ${res.text.slice(0, 300)}` };
    return { ok: true, data: res.json };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}

/** Signed-in Azure identity + tenants + subscriptions. */
export async function azureWhoami(): Promise<AzureResult> {
  const tenants = await azureArmGet('/tenants?api-version=2022-12-01');
  const subs = await azureListSubscriptions();
  if (!tenants.ok && !subs.ok) return { ok: false, error: tenants.error ?? subs.error };
  return { ok: true, data: { tenants: (tenants.data as { value?: unknown })?.value ?? [], subscriptions: subs.ok ? subs.data : [] } };
}

export async function azureListSubscriptions(): Promise<AzureResult> {
  const r = await azureArmGet('/subscriptions?api-version=2022-12-01');
  if (!r.ok) return r;
  const value = (r.data as { value?: Array<{ subscriptionId: string; displayName: string; state: string }> })?.value ?? [];
  return { ok: true, data: value.map((s) => ({ subscriptionId: s.subscriptionId, displayName: s.displayName, state: s.state })) };
}

export async function azureListResourceGroups(subscriptionId: string): Promise<AzureResult> {
  if (!subscriptionId) return { ok: false, error: 'subscriptionId required' };
  const r = await azureArmGet(`/subscriptions/${encodeURIComponent(subscriptionId)}/resourcegroups?api-version=2022-09-01`);
  if (!r.ok) return r;
  const value = (r.data as { value?: Array<{ name: string; location: string }> })?.value ?? [];
  return { ok: true, data: value.map((g) => ({ name: g.name, location: g.location })) };
}

export async function azureListResources(subscriptionId: string, resourceGroup?: string): Promise<AzureResult> {
  if (!subscriptionId) return { ok: false, error: 'subscriptionId required' };
  const path = resourceGroup
    ? `/subscriptions/${encodeURIComponent(subscriptionId)}/resourceGroups/${encodeURIComponent(resourceGroup)}/resources?api-version=2021-04-01`
    : `/subscriptions/${encodeURIComponent(subscriptionId)}/resources?api-version=2021-04-01`;
  const r = await azureArmGet(path);
  if (!r.ok) return r;
  const value = (r.data as { value?: Array<{ name: string; type: string; location: string }> })?.value ?? [];
  return { ok: true, data: value.map((x) => ({ name: x.name, type: x.type, location: x.location })) };
}

function vaultBase(vault: string): string {
  return /^https?:\/\//i.test(vault) ? vault.replace(/\/$/, '') : `https://${vault}.vault.azure.net`;
}

/** List Key Vault secret NAMES (metadata only — no values). */
export async function keyVaultListSecrets(vault: string): Promise<AzureResult> {
  if (!vault) return { ok: false, error: 'vault name/url required' };
  try {
    const tok = await token(KV_SCOPE);
    const res = await getJson(`${vaultBase(vault)}/secrets?api-version=7.4`, tok);
    if (res.status < 200 || res.status >= 300) return { ok: false, error: `Key Vault HTTP ${res.status}: ${res.text.slice(0, 300)}` };
    const value = (res.json as { value?: Array<{ id: string; attributes?: { enabled?: boolean } }> })?.value ?? [];
    return { ok: true, data: value.map((s) => ({ name: s.id.split('/').pop(), enabled: s.attributes?.enabled })) };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}

/** Get a Key Vault secret VALUE. Sensitive — gated at the tool layer. */
export async function keyVaultGetSecret(vault: string, name: string): Promise<AzureResult> {
  if (!vault || !name) return { ok: false, error: 'vault and secret name required' };
  try {
    const tok = await token(KV_SCOPE);
    const res = await getJson(`${vaultBase(vault)}/secrets/${encodeURIComponent(name)}?api-version=7.4`, tok);
    if (res.status < 200 || res.status >= 300) return { ok: false, error: `Key Vault HTTP ${res.status}: ${res.text.slice(0, 300)}` };
    const j = res.json as { value?: string };
    return { ok: true, data: { name, value: j?.value } };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}
