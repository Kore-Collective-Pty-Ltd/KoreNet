import { createHash, generateKeyPairSync } from 'node:crypto';
import { once } from 'node:events';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { AddressInfo } from 'node:net';
import type { Server } from 'node:http';
import { app } from './index';

const tenantId = '11111111-1111-4111-8111-111111111111';
const objectId = '22222222-2222-4222-8222-222222222222';
const clientId = '44444444-4444-4444-8444-444444444444';
const approvalEnvKeys = [
  'SIGNING_APPROVAL_ENABLED', 'SIGNING_APPROVAL_TENANT_ID', 'SIGNING_APPROVAL_AUDIENCE',
  'SIGNING_APPROVAL_REQUIRED_SCOPE', 'SIGNING_APPROVAL_SOURCE_CHANNEL',
  'SIGNING_APPROVAL_AUTHORITY_REGISTRY_FILE', 'SIGNING_APPROVAL_BINDINGS_FILE',
  'KORENET_AUTHORITY_REGISTRY_SHA256', 'KORENET_APPROVAL_BINDINGS_SHA256',
  'SIGNING_APPROVAL_TEAMS_WEBHOOK_URL', 'SIGN_EVENT_TOPIC', 'SERVICE_BUS_NAMESPACE_FQDN',
];

async function withServer<T>(operation: (baseUrl: string) => Promise<T>): Promise<T> {
  const server: Server = app.listen(0, '127.0.0.1');
  await once(server, 'listening');
  try {
    const address = server.address() as AddressInfo;
    return await operation(`http://127.0.0.1:${address.port}`);
  } finally {
    server.close();
    await once(server, 'close').catch(() => undefined);
  }
}

function preserveEnv() {
  const original = new Map(approvalEnvKeys.map(key => [key, process.env[key]]));
  return () => {
    for (const key of approvalEnvKeys) {
      const value = original.get(key);
      if (value === undefined) delete process.env[key]; else process.env[key] = value;
    }
  };
}

function writeApprovalFixture(directory: string) {
  const pair = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const publicKeyPem = pair.publicKey.export({ format: 'pem', type: 'spki' }).toString();
  const registry = JSON.stringify([{ authorityId: 'test-authority', enabled: true, roles: ['operator'],
    sourceChannels: ['approved-test-channel'], algorithms: ['RS256'], publicKeyPem, automated: false }]);
  const bindings = JSON.stringify([{ authorityId: 'test-authority', authorityRole: 'operator',
    sourceChannel: 'approved-test-channel', tenantId, objectId, clientId,
    keyId: 'https://test-vault.vault.azure.net/keys/test-key/version1', runbookIds: ['RB-TEST-001'] }]);
  const registryPath = join(directory, 'registry.json');
  const bindingsPath = join(directory, 'bindings.json');
  writeFileSync(registryPath, registry);
  writeFileSync(bindingsPath, bindings);
  return {
    SIGNING_APPROVAL_ENABLED: 'true', SIGNING_APPROVAL_TENANT_ID: tenantId,
    SIGNING_APPROVAL_AUDIENCE: 'approval-service', SIGNING_APPROVAL_REQUIRED_SCOPE: 'approval.sign',
    SIGNING_APPROVAL_SOURCE_CHANNEL: 'approved-test-channel',
    SIGNING_APPROVAL_AUTHORITY_REGISTRY_FILE: registryPath, SIGNING_APPROVAL_BINDINGS_FILE: bindingsPath,
    KORENET_AUTHORITY_REGISTRY_SHA256: createHash('sha256').update(registry, 'utf8').digest('hex'),
    KORENET_APPROVAL_BINDINGS_SHA256: createHash('sha256').update(bindings, 'utf8').digest('hex'),
    SIGNING_APPROVAL_TEAMS_WEBHOOK_URL: 'https://example.invalid/webhook',
    SIGN_EVENT_TOPIC: 'korenet-audit-events', SERVICE_BUS_NAMESPACE_FQDN: 'test.servicebus.windows.net',
  };
}

test('approval readiness is 503 when the capability is disabled', async () => {
  const restore = preserveEnv();
  try {
    for (const key of approvalEnvKeys) delete process.env[key];
    await withServer(async baseUrl => {
      const response = await fetch(`${baseUrl}/approval/readyz`);
      expect(response.status).toBe(503);
      expect(await response.json()).toMatchObject({ status: 'not ready', runbookApproval: { state: 'disabled', configured: false } });
    });
  } finally { restore(); }
});

test('approval readiness is 200 only with complete pinned approval configuration', async () => {
  const restore = preserveEnv();
  const directory = mkdtempSync(join(tmpdir(), 'signing-index-approval-test-'));
  try {
    Object.assign(process.env, writeApprovalFixture(directory));
    await withServer(async baseUrl => {
      const response = await fetch(`${baseUrl}/approval/readyz`);
      expect(response.status).toBe(200);
      expect(await response.json()).toMatchObject({ status: 'ready', runbookApproval: { state: 'configured', configured: true } });
    });
  } finally { restore(); rmSync(directory, { recursive: true, force: true }); }
});

test('approval readiness fails closed when enabled configuration is incomplete', async () => {
  const restore = preserveEnv();
  try {
    for (const key of approvalEnvKeys) delete process.env[key];
    process.env['SIGNING_APPROVAL_ENABLED'] = 'true';
    await withServer(async baseUrl => {
      const response = await fetch(`${baseUrl}/approval/readyz`);
      expect(response.status).toBe(503);
      expect(await response.json()).toMatchObject({ status: 'not ready', runbookApproval: { state: 'not-ready', configured: false } });
    });
  } finally { restore(); }
});
