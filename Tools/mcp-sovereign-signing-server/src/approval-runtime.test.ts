import { createHash, generateKeyPairSync } from 'node:crypto';
import { mkdtempSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { SignJWT } from 'jose';
import { KeyClient } from '@azure/keyvault-keys';
import { approvalAuthenticator, approvalAuthConfig, approvalCapability, approvalKey, loadApprovalPolicy } from './approval-runtime';

const pair = generateKeyPairSync('rsa', { modulusLength: 2048 });
const tenantId = '11111111-1111-4111-8111-111111111111';
const objectId = '22222222-2222-4222-8222-222222222222';
const clientId = '44444444-4444-4444-8444-444444444444';
const config = { tenantId, audience: 'approval-service', scope: 'approval.sign', sourceChannel: 'approved-test-channel' };
const authenticate = approvalAuthenticator(config, async () => pair.publicKey);
async function token(overrides: Record<string, unknown> = {}) {
  return new SignJWT({ tid: tenantId, oid: objectId, azp: clientId, scp: 'approval.sign', ...overrides })
    .setProtectedHeader({ alg: 'RS256' }).setIssuer(`https://login.microsoftonline.com/${tenantId}/v2.0`)
    .setAudience('approval-service').setIssuedAt().setExpirationTime('10m').sign(pair.privateKey);
}

test('requires a delegated, signature-valid, tenant/audience/scope-bound token', async () => {
  expect(await authenticate(`Bearer ${await token()}`)).toMatchObject({ tenantId, objectId });
});
test.each(['missing', 'bad-signature', 'wrong-tenant', 'app-token', 'missing-scope'])('rejects %s', async fault => {
  let header: string | undefined;
  if (fault === 'bad-signature') header = 'Bearer invalid.jwt.value';
  if (fault === 'wrong-tenant') header = `Bearer ${await token({ tid: objectId })}`;
  if (fault === 'app-token') header = `Bearer ${await token({ idtyp: 'app' })}`;
  if (fault === 'missing-scope') header = `Bearer ${await token({ scp: 'unrelated' })}`;
  await expect(authenticate(header)).rejects.toThrow();
});
test('requires explicit auth configuration, with no inferred tenant or signer', () => {
  expect(() => approvalAuthConfig({})).toThrow();
});
test('does not change legacy behavior when the new capability is disabled', async () => {
  expect(await approvalCapability({})).toEqual({ state: 'disabled', configured: false });
});
test('fails closed on enabled but incomplete configuration', async () => {
  expect(await approvalCapability({ SIGNING_APPROVAL_ENABLED: 'true' }))
    .toMatchObject({ state: 'not-ready', configured: false });
});

test.each([
  [403, 'APPROVAL_KEY_ACCESS_DENIED'],
  [404, 'APPROVAL_KEY_NOT_FOUND'],
  [500, 'APPROVAL_KEY_SERVICE_UNAVAILABLE'],
])('reports safe Key Vault failure code for HTTP %s', async (statusCode, code) => {
  const read = jest.spyOn(KeyClient.prototype, 'getKey').mockRejectedValue({ statusCode, message: 'withheld upstream details' });
  try {
    await expect(approvalKey('https://test-vault.vault.azure.net/keys/test-key/version1',
      { getToken: async () => null })).rejects.toMatchObject({ code });
  } finally { read.mockRestore(); }
});

test('pins the same current registry bytes as the executor and refuses a rotated unapproved revision', async () => {
  const directory = mkdtempSync(join(tmpdir(), 'approval-revision-test-'));
  const registry = join(directory, 'registry.json');
  const bindings = join(directory, 'bindings.json');
  const raw = JSON.stringify([{ authorityId: 'test', enabled: true, roles: ['operator'],
    sourceChannels: ['test-channel'], algorithms: ['RS256'], publicKeyPem: 'public-key-fixture' }]);
  writeFileSync(registry, raw);
  const bindingBytes = JSON.stringify([{ authorityId: 'test', authorityRole: 'operator',
    sourceChannel: 'test-channel', tenantId, objectId, clientId,
    keyId: 'https://test-vault.vault.azure.net/keys/test-key/version1', runbookIds: ['RB-TEST-001'] }]);
  writeFileSync(bindings, bindingBytes);
  const env = {
    SIGNING_APPROVAL_AUTHORITY_REGISTRY_FILE: registry, SIGNING_APPROVAL_BINDINGS_FILE: bindings,
    KORENET_AUTHORITY_REGISTRY_SHA256: createHash('sha256').update(raw).digest('hex'),
    KORENET_APPROVAL_BINDINGS_SHA256: createHash('sha256').update(bindingBytes).digest('hex'),
  };
  try {
    expect((await loadApprovalPolicy(env)).registrySha256).toBe(env.KORENET_AUTHORITY_REGISTRY_SHA256);
    writeFileSync(bindings, bindingBytes.replace('operator', 'other-role'));
    await expect(loadApprovalPolicy(env)).rejects.toMatchObject({ code: 'APPROVAL_BINDING_REVISION_MISMATCH' });
    writeFileSync(bindings, bindingBytes);
    writeFileSync(registry, raw.replace('"enabled":true', '"enabled":false'));
    await expect(loadApprovalPolicy(env)).rejects.toMatchObject({ code: 'APPROVAL_REGISTRY_REVISION_MISMATCH' });
  } finally {
    unlinkSync(registry); unlinkSync(bindings); rmdirSync(directory);
  }
});
