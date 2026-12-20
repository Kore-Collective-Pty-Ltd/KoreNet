import { constants, createHash, generateKeyPairSync, privateEncrypt, verify } from 'node:crypto';
import {
  ApprovalSigningError, parseApprovalPolicy, RunbookApprovalSigner,
  type ApprovalSignerDependencies,
} from './approval-signer';
import { approvalCanonicalize, approvalHash, approvalRequestSchema } from './approval-contract';

const pair = generateKeyPairSync('rsa', { modulusLength: 2048 });
const other = generateKeyPairSync('rsa', { modulusLength: 2048 });
const pem = pair.publicKey.export({ format: 'pem', type: 'spki' }).toString();
const tenantId = '11111111-1111-4111-8111-111111111111';
const objectId = '22222222-2222-4222-8222-222222222222';
const clientId = '44444444-4444-4444-8444-444444444444';
const sourceChannel = 'approved-test-channel';
const cid = '33333333-3333-4333-8333-333333333333';
const now = new Date('2026-10-24T16:00:00Z');
const parameters = { image: 'candidate', execute: false, nested: { '2': 'two', '10': 'ten' } };
const request = {
  runbookId: 'RB-TEST-001', correlationId: cid, parameters,
  parametersSha256: approvalHash(parameters), lifetimeSeconds: 240,
};
const authority = { authorityId: 'test-authority', enabled: true, roles: ['operator'],
  sourceChannels: ['approved-test-channel'], algorithms: ['RS256'], publicKeyPem: pem, automated: false };
const binding = { authorityId: 'test-authority', authorityRole: 'operator', sourceChannel: 'approved-test-channel',
  tenantId, objectId, clientId, keyId: 'https://test-vault.vault.azure.net/keys/test-key/version1', runbookIds: ['RB-TEST-001'] };

function setup() {
  const policy = parseApprovalPolicy([authority], [binding], 'revision-1');
  const sign = jest.fn(async (digest: Buffer) => privateEncrypt(
    { key: pair.privateKey, padding: constants.RSA_PKCS1_PADDING },
    Buffer.concat([Buffer.from('3031300d060960864801650304020105000420', 'hex'), digest]),
  ));
  const deps: ApprovalSignerDependencies = {
    authenticate: jest.fn(async () => ({ tenantId, objectId, clientId, sourceChannel, expiresAt: now.getTime() + 600_000 })),
    loadPolicy: jest.fn(async () => policy),
    key: jest.fn(async () => ({ publicKeyPem: pem, enabled: true, sign })),
    audit: jest.fn(async () => undefined), now: () => now,
    nonce: () => 'test-nonce-0000000000000001',
  };
  return { deps, policy, sign, signer: new RunbookApprovalSigner(deps) };
}

test('signs exact executor-compatible payload and returns a complete non-executed request', async () => {
  const { signer, deps } = setup();
  const result = await signer.sign(request, 'Bearer test');
  expect(result.parameters).toEqual(parameters);
  expect(result.confirmationPhrase).toBe('CONFIRM RUNBOOK EXECUTION: RB-TEST-001');
  const { signature, ...unsigned } = result.approvalEnvelope;
  expect(verify('sha256', Buffer.from(approvalCanonicalize(unsigned)), pair.publicKey,
    Buffer.from(signature, 'base64'))).toBe(true);
  expect(unsigned.expiresAt).toBe('2026-10-24T16:04:00.000Z');
  expect(unsigned.parametersSha256).toBe(approvalHash(parameters));
  expect(deps.audit).toHaveBeenCalledWith(expect.objectContaining({
    eventType: 'runbook.approval.signed', correlationId: cid, parametersSha256: request.parametersSha256,
  }));
  const audit = (deps.audit as jest.Mock).mock.calls[0][0];
  expect(audit).not.toHaveProperty('parameters');
  expect(audit).not.toHaveProperty('signature');
});

test('canonicalization matches the executor for numeric keys and Unicode', () => {
  expect(approvalCanonicalize({ '2': 2, '10': 10, nested: { z: '\u00e9', a: true } }))
    .toBe('{"10":10,"2":2,"nested":{"a":true,"z":"\u00e9"}}');
  expect(approvalHash({ a: 1 })).toBe(createHash('sha256').update('{"a":1}').digest('hex'));
});

test.each([0, 301, -1])('rejects invalid lifetime %s', lifetimeSeconds => {
  expect(() => approvalRequestSchema.parse({ ...request, lifetimeSeconds })).toThrow();
});

test('does not allow caller-selected authority or keys', async () => {
  const { signer, sign } = setup();
  await expect(signer.sign({ ...request, authorityId: 'someone-else' }, 'Bearer test')).rejects.toThrow();
  expect(sign).not.toHaveBeenCalled();
});

test('rejects parameter tampering before authentication or signing', async () => {
  const { signer, deps, sign } = setup();
  await expect(signer.sign({ ...request, parametersSha256: '0'.repeat(64) }, 'Bearer test'))
    .rejects.toMatchObject({ code: 'APPROVAL_PARAMETER_HASH_MISMATCH' });
  expect(deps.authenticate).not.toHaveBeenCalled();
  expect(sign).not.toHaveBeenCalled();
});

test.each(['disabled', 'role', 'channel', 'algorithm', 'runbook', 'subject', 'client'])('refuses authority violation: %s', async fault => {
  const { signer, deps, policy, sign } = setup();
  if (fault === 'disabled') policy.authorities[0].enabled = false;
  if (fault === 'role') policy.authorities[0].roles = [];
  if (fault === 'channel') policy.authorities[0].sourceChannels = [];
  if (fault === 'algorithm') policy.authorities[0].algorithms = [];
  if (fault === 'runbook') policy.bindings[0].runbookIds = [];
  if (fault === 'subject') deps.authenticate = async () => ({ tenantId, objectId: cid, clientId, sourceChannel, expiresAt: now.getTime() + 600_000 });
  if (fault === 'client') policy.bindings[0].clientId = cid;
  await expect(signer.sign(request, 'Bearer test')).rejects.toBeInstanceOf(ApprovalSigningError);
  expect(sign).not.toHaveBeenCalled();
});

test('rejects a vault key that does not match the live registry', async () => {
  const { signer, deps, sign } = setup();
  deps.key = async () => ({ publicKeyPem: other.publicKey.export({ type: 'spki', format: 'pem' }).toString(), enabled: true, sign });
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_KEY_NOT_TRUSTED' });
  expect(sign).not.toHaveBeenCalled();
});

test('rejects expiry beyond caller credentials', async () => {
  const { signer, deps, sign } = setup();
  deps.authenticate = async () => ({ tenantId, objectId, clientId, sourceChannel, expiresAt: now.getTime() + 10_000 });
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_IDENTITY_OR_KEY_EXPIRED' });
  expect(sign).not.toHaveBeenCalled();
});

test('does not release a signature if the authority changes while signing', async () => {
  const { signer, deps, policy } = setup();
  (deps.loadPolicy as jest.Mock).mockResolvedValueOnce(policy).mockResolvedValue({ ...policy, revision: 'changed' });
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_POLICY_CHANGED' });
  expect(deps.audit).not.toHaveBeenCalled();
});

test('does not release a signature when audit publication fails', async () => {
  const { signer, deps } = setup();
  deps.audit = async () => { throw new Error('EventBus unavailable'); };
  await expect(signer.sign(request, 'Bearer test')).rejects.toThrow('EventBus unavailable');
});

test('independently verifies the returned signature before release', async () => {
  const { signer, sign } = setup();
  sign.mockResolvedValue(Buffer.from('invalid'));
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_SIGNATURE_INVALID' });
});

test('rejects ambiguous caller or registry entries', () => {
  expect(() => parseApprovalPolicy([authority, authority], [binding], 'rev')).toThrow('APPROVAL_AUTHORITY_DUPLICATE');
  expect(() => parseApprovalPolicy([authority], [binding, binding], 'rev')).toThrow('APPROVAL_BINDING_AMBIGUOUS');
});

test('rejects a source channel forbidden by the executor even if configured', () => {
  expect(() => parseApprovalPolicy([authority], [{ ...binding, sourceChannel: 'Pandora' }], 'rev')).toThrow();
});

test('does not release an envelope revoked during audit delivery', async () => {
  const { signer, deps, policy } = setup();
  let calls = 0;
  deps.loadPolicy = async () => {
    calls++;
    return calls === 3 ? { ...policy, revision: 'revoked-after-audit' } : policy;
  };
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_POLICY_CHANGED' });
});

test('does not release an envelope that expired while awaiting audit', async () => {
  const { signer, deps } = setup();
  let time = now;
  deps.now = () => time;
  deps.audit = async () => { time = new Date(now.getTime() + 240_000); };
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_EXPIRED_BEFORE_RELEASE' });
});

test('rejects disabled or expiring vault keys before signing', async () => {
  const { signer, deps, sign } = setup();
  deps.key = async () => ({ publicKeyPem: pem, enabled: false, sign });
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_IDENTITY_OR_KEY_EXPIRED' });
  deps.key = async () => ({ publicKeyPem: pem, enabled: true, expiresAt: now.getTime() + 20_000, sign });
  await expect(signer.sign(request, 'Bearer test')).rejects.toMatchObject({ code: 'APPROVAL_IDENTITY_OR_KEY_EXPIRED' });
  expect(sign).not.toHaveBeenCalled();
});
