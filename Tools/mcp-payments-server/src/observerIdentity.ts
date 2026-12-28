import { OnBehalfOfCredential } from '@azure/identity';
import { readFile } from 'node:fs/promises';
import { AsyncLocalStorage } from 'node:async_hooks';
import { createRemoteJWKSet, jwtVerify } from 'jose';
import { z } from 'zod';

const uuid = z.string().uuid();
const configured = () => {
  const tenant = uuid.parse(process.env.ENTRA_TENANT_ID);
  const client = uuid.parse(process.env.PAYMENTS_MCP_CLIENT_ID);
  const gateway = uuid.parse(process.env.PAYMENTS_GATEWAY_CLIENT_ID);
  const file = process.env.AZURE_FEDERATED_TOKEN_FILE;
  const scope = process.env.PAYMENTS_API_READ_SCOPE;
  const api = new URL(process.env.KORENET_API_BASE_URL ?? '');
  if (!file || !scope || !/^api:\/\/[a-zA-Z0-9.-]+\/transfers\.read$/.test(scope) ||
      api.protocol !== 'https:' || api.username || api.password || api.search || api.hash ||
      client === gateway || scope === 'api://' + client + '/transfers.read') throw Error('Observer binding unavailable');
  return { tenant, client, gateway, file, scope };
};

export function observerReady() {
  try { configured(); return true; } catch { return false; }
}

let keys: ReturnType<typeof createRemoteJWKSet> | undefined;
export async function authenticateObserver(header?: string) {
  const { tenant, client, gateway, file, scope } = configured();
  const assertion = /^Bearer ([^\s]+)$/i.exec(header ?? '')?.[1];
  if (!assertion) throw Error('Authentication required');
  keys ??= createRemoteJWKSet(new URL('https://login.microsoftonline.com/' + tenant + '/discovery/v2.0/keys'));
  const { payload } = await jwtVerify(assertion, keys, {
    issuer: 'https://login.microsoftonline.com/' + tenant + '/v2.0',
    audience: client, algorithms: ['RS256'], requiredClaims: ['exp', 'iat', 'oid', 'tid', 'azp', 'scp'],
  });
  if (payload.tid !== tenant || payload.azp !== gateway || payload.idtyp === 'app' ||
      typeof payload.scp !== 'string' || !payload.scp.split(' ').includes('Payments.Read')) {
    throw Error('Delegated observer required');
  }
  const principal = tenant + '/' + uuid.parse(payload.oid);
  return {
    principal,
    async apiToken() {
      const credential = new OnBehalfOfCredential({
        tenantId: tenant, clientId: client, userAssertionToken: assertion,
        getAssertion: async () => (await readFile(file, 'utf8')).trim(),
      });
      const result = await credential.getToken(scope, { abortSignal: AbortSignal.timeout(8000) });
      if (!result?.token) throw Error('No delegated API token');
      return result.token;
    },
  };
}

export const observer = new AsyncLocalStorage<Awaited<ReturnType<typeof authenticateObserver>>>();
