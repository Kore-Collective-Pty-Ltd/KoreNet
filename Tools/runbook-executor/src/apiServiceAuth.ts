// Trusted-topology service-token minting for executor -> korenet-api calls.
//
// RUNBOOK-EXECUTOR-API-JWT-SIGNING-KEY (mounted as
// KORENET_TENANT_PROVISIONING_SIGNING_KEY) is a copy of the API's effective
// KORENET_JWT_SECRET. The KORENET_API_JWT_SECRET mount is JWT--SecretKey — the
// older tenant-provisioning key — and tokens minted under it are rejected 401.
// See deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml.

import { createHmac } from 'node:crypto';
import fs from 'node:fs';

export const DEFAULT_API_JWT_SIGNING_KEY_FILE =
  '/mnt/runbook-executor-kv/KORENET_TENANT_PROVISIONING_SIGNING_KEY';

export const API_SERVICE_TOKEN_TTL_SECONDS = 300;

function base64Url(value: Buffer | string): string {
  return Buffer.from(value).toString('base64url');
}

function jwtKeyBytes(secret: string): Buffer {
  return secret.startsWith('base64:')
    ? Buffer.from(secret.slice('base64:'.length), 'base64')
    : Buffer.from(secret, 'utf8');
}

export function mintKoreNetApiServiceToken(
  secret: string,
  nowSeconds = Math.floor(Date.now() / 1000),
): string {
  if (!secret.trim()) throw new Error('KoreNet API JWT signing key is empty');
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(JSON.stringify({
    iss: 'korenet.cloud',
    aud: 'api.korenet.cloud',
    sub: 'mcp-runbook-executor',
    email: 'mcp-runbook-executor@korenet.cloud',
    role: 'orchestration_operator',
    roles: ['orchestration_operator'],
    iat: nowSeconds,
    nbf: nowSeconds,
    exp: nowSeconds + API_SERVICE_TOKEN_TTL_SECONDS,
  }));
  const signingInput = `${header}.${payload}`;
  const signature = createHmac('sha256', jwtKeyBytes(secret)).update(signingInput, 'ascii').digest();
  return `${signingInput}.${base64Url(signature)}`;
}

export function resolveApiServiceToken(
  apiToken: string | undefined,
  signingKeyFile: string,
  errorLabel: string,
): string {
  if (apiToken?.trim()) return apiToken.trim();
  let secret: string;
  try {
    secret = fs.readFileSync(signingKeyFile, 'utf8').trim();
  } catch (error) {
    throw new Error(`${errorLabel} is unavailable: ${String(error)}`);
  }
  return mintKoreNetApiServiceToken(secret);
}
