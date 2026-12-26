import { createHmac } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';
import { dispatchKoreopsCredentialRunbook as dispatch, KOREOPS_CREDENTIAL_RUNBOOK_ID as runbookId, KoreopsCredentialStore } from './koreopsCredentialRunbook';

const correlationId = '12cb935e-52fc-4ccf-a564-4a8d53f37046';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
const parameters = { executionIntentObject: { runbookId, requestedAction: 'PROVISION_DEDICATED_KOREOPS_CREDENTIALS', movesMoney: false } };
test('credential handler is registered and spec ships in both executor image paths', () => {
  const root = resolve(__dirname, '../../..');
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: KOREOPS_CREDENTIAL_RUNBOOK_ID');
  expect(source).toContain('await dispatchKoreopsCredentialRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  const path = `config/runbooks/${runbookId}.yaml`;
  const spec = parse(readFileSync(resolve(root, path), 'utf8'));
  expect(spec.gates.rs256ApprovalEnvelope).toBe('required');
  expect(spec.bindings.status).toContain('not applied');
  for (const dockerfile of ['Dockerfile', 'Dockerfile.overlay'])
    expect(readFileSync(resolve(root, 'Tools/runbook-executor', dockerfile), 'utf8')).toContain(`COPY ${path} ./${path}`);
  expect(readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8')).toContain(`Copy-RepoPath "${path}"`);
});
function fixture() {
  const writes: Array<{ name: string; value: string; tags: Record<string, string>; expiresOn?: Date }> = [];
  const port: KoreopsCredentialStore = {
    find: jest.fn(async () => []),
    write: jest.fn(async (name, value, tags, expiresOn) => {
      writes.push({ name, value, tags, expiresOn });
      return { name, version: 'e'.repeat(32), tags };
    }),
  };
  return { port, writes };
}

test('renewal signs with pinned existing key and writes only a new bearer', async () => {
  const { port, writes } = fixture();
  const issuanceId = 'a'.repeat(32), jwtVersion = 'b'.repeat(32), aesVersion = 'c'.repeat(32);
  const key = Buffer.alloc(64, 7).toString('base64');
  port.read = jest.fn(async (name, version) => ({ name, version, value: key, enabled: true,
    tags: { owner: 'koreops-readonly', issuanceId, purpose: 'jwt-signing-key' } }));
  const request = { execute: true, renewal: { issuanceId, jwtVersion, aesVersion },
    executionIntentObject: { ...parameters.executionIntentObject, requestedAction: 'RENEW_KOREOPS_BEARER_ONLY' } };
  const result = await dispatch(correlationId, phrase, runbookId, request, port);
  expect(result.status).toBe('COMPLETED'); expect(writes).toHaveLength(1);
  expect(port.read).toHaveBeenCalledWith(`koreops-${issuanceId}-jwt-signing-key`, jwtVersion);
  expect(writes[0].tags.purpose).toBe('mcp-bearer');
  const [header, payload, signature] = writes[0].value.split('.');
  expect(signature).toBe(createHmac('sha256', key).update(`${header}.${payload}`).digest('base64url'));
  const receipt = JSON.parse(result.stdoutTail);
  expect(receipt.references.slice(0, 2).map((entry: { version: string }) => entry.version)).toEqual([jwtVersion, aesVersion]);
  expect(receipt.rolloutReferences.jwt.name).toBe(`koreops-${issuanceId}-backend`);
  expect(result.stdoutTail).not.toContain(key); expect(result.stdoutTail).not.toContain(writes[0].value);
  writes.length = 0;
  port.read = jest.fn(async (name, version) => ({ name, version, value: key, enabled: false }));
  expect((await dispatch(correlationId, phrase, runbookId, request, port)).status).toBe('FAILED');
  expect(writes).toHaveLength(0);
});

test('renewal requires explicit matching intent and pinned references even in dry-run', async () => {
  const { port } = fixture();
  expect((await dispatch(correlationId, phrase, runbookId, { ...parameters,
    renewal: { issuanceId: 'a'.repeat(32), jwtVersion: 'b'.repeat(32), aesVersion: 'c'.repeat(32) } }, port)).status).toBe('FAILED');
  expect((await dispatch(correlationId, phrase, runbookId, { executionIntentObject: {
    ...parameters.executionIntentObject, requestedAction: 'RENEW_KOREOPS_BEARER_ONLY' } }, port)).status).toBe('FAILED');
  expect(port.write).not.toHaveBeenCalled();
});

test.each([
  { enabled: false }, { version: 'f'.repeat(32) }, { tags: { owner: 'other' } },
  { value: 'malformed' }, { expiresOn: new Date(0) }, { notBefore: new Date('2100-01-01') },
])('renewal refuses invalid pinned key metadata without writing a bearer: %j', async overrides => {
  const { port } = fixture();
  const renewal = { issuanceId: 'a'.repeat(32), jwtVersion: 'b'.repeat(32), aesVersion: 'c'.repeat(32) };
  port.read = jest.fn(async (name, version) => ({ name, version, value: Buffer.alloc(64, 5).toString('base64'), enabled: true,
    tags: { owner: 'koreops-readonly', issuanceId: renewal.issuanceId, purpose: 'jwt-signing-key' }, ...overrides }));
  const result = await dispatch(correlationId, phrase, runbookId, { execute: true, renewal,
    executionIntentObject: { ...parameters.executionIntentObject, requestedAction: 'RENEW_KOREOPS_BEARER_ONLY' } }, port);
  expect(result.status).toBe('FAILED'); expect(port.write).not.toHaveBeenCalled();
});

test('renewal dry-run is offline and missing/read-failing adapters cannot issue tokens', async () => {
  const { port } = fixture();
  const request = { renewal: { issuanceId: 'a'.repeat(32), jwtVersion: 'b'.repeat(32), aesVersion: 'c'.repeat(32) },
    executionIntentObject: { ...parameters.executionIntentObject, requestedAction: 'RENEW_KOREOPS_BEARER_ONLY' } };
  expect((await dispatch(correlationId, phrase, runbookId, request, port)).status).toBe('COMPLETED');
  expect(port.find).not.toHaveBeenCalled();
  expect((await dispatch(correlationId, phrase, runbookId, { ...request, execute: true }, port)).status).toBe('FAILED');
  port.read = async () => { throw new Error('sensitive-key-material'); };
  const result = await dispatch(correlationId, phrase, runbookId, { ...request, execute: true }, port);
  expect(result.status).toBe('FAILED'); expect(JSON.stringify(result)).not.toContain('sensitive-key-material');
  expect(port.write).not.toHaveBeenCalled();
});

test('default dry-run neither contacts Key Vault nor produces credentials', async () => {
  const { port } = fixture();
  const result = await dispatch(correlationId, phrase, runbookId, parameters, port);
  expect(result.status).toBe('COMPLETED');
  expect(port.find).not.toHaveBeenCalled(); expect(port.write).not.toHaveBeenCalled();
  expect(JSON.parse(result.stdoutTail).references).toEqual([]);
});

test('rejects wrong confirmation and arbitrary vault/secret/value inputs', async () => {
  const { port } = fixture();
  expect((await dispatch(correlationId, 'yes', runbookId, parameters, port)).status).toBe('FAILED');
  for (const overrides of [{ vaultUrl: 'https://other.vault.azure.net' }, { value: 'secret' }, { execute: 'true' }, { tokenLifetimeMinutes: 0 }, { tokenLifetimeMinutes: 1441 }])
    expect((await dispatch(correlationId, phrase, runbookId, { ...parameters, ...overrides }, port)).status).toBe('FAILED');
  expect(port.find).not.toHaveBeenCalled(); expect(port.write).not.toHaveBeenCalled();
});

test('creates independently generated dedicated keys and a verifiable expiring token without disclosure', async () => {
  const { port, writes } = fixture();
  const result = await dispatch(correlationId, phrase, runbookId, { ...parameters, execute: true }, port);
  expect(result.status).toBe('COMPLETED'); expect(writes).toHaveLength(3);
  const [jwt, aes, bearer] = writes;
  expect(Buffer.from(jwt.value, 'base64')).toHaveLength(64);
  expect(Buffer.from(aes.value, 'base64')).toHaveLength(32);
  expect(jwt.value).not.toBe(aes.value);
  const [header, payload, signature] = bearer.value.split('.');
  expect(signature).toBe(createHmac('sha256', Buffer.from(jwt.value, 'utf8')).update(`${header}.${payload}`).digest('base64url'));
  expect(JSON.parse(Buffer.from(payload, 'base64url').toString())).toMatchObject({ sub: 'mcp-koreops', scope: 'koreops.read', aud: 'api.korenet.cloud', iss: 'korenet.cloud' });
  expect(bearer.expiresOn!.getTime()).toBeGreaterThan(Date.now());
  expect(aes.expiresOn).toBeUndefined();
  const receipt = JSON.parse(result.stdoutTail);
  expect(receipt.bindingManifests).toHaveLength(2);
  expect(receipt.bindingManifests[0].spec.secretObjects[0].data.map((entry: { key: string }) => entry.key)).toEqual(['jwt-signing-key', 'aes256-key']);
  expect(receipt.bindingManifests[1].spec.secretObjects[0].data.map((entry: { key: string }) => entry.key)).toEqual(['mcp-bearer']);
  expect(receipt.requiredCsiMounts[0].volume.csi.driver).toBe('secrets-store.csi.k8s.io');
  for (const write of writes) {
    expect(write.name).toMatch(/^koreops-[a-f0-9]{32}-(jwt-signing-key|aes256-key|mcp-bearer)$/);
    expect(JSON.stringify(result)).not.toContain(write.value);
  }
});

test('prior correlation blocks duplicate issuance and partial failure retains references without leaking SDK errors', async () => {
  const { port } = fixture();
  port.find = async () => [{ name: 'prior-issuance' }];
  expect((await dispatch(correlationId, phrase, runbookId, { ...parameters, execute: true }, port)).status).toBe('FAILED');
  expect(port.write).not.toHaveBeenCalled();
  port.find = async () => [];
  port.write = async () => { throw new Error('sensitive-sdk-secret'); };
  const result = await dispatch(correlationId, phrase, runbookId, { ...parameters, execute: true }, port);
  expect(result.status).toBe('FAILED');
  expect(JSON.parse(result.stdoutTail).attemptedNames).toHaveLength(1);
  expect(JSON.stringify(result)).not.toContain('sensitive-sdk-secret');
});
