import { describe, expect, jest, test } from '@jest/globals';
import { generateKeyPairSync } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { type KeyClient, type KeyVaultKey, type KeyProperties } from '@azure/keyvault-keys';
import { type TableClient } from '@azure/data-tables';
import { dispatchLedgerFreezeIssuerKeyRunbook, ISSUER_KEY_NAME, ISSUER_KEY_RESERVATION_PARTITION, LEDGER_FREEZE_ISSUER_KEY_ID, ledgerFreezeIssuerKeySchema } from './ledgerFreezeIssuerKeyRunbook';

const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const correlationId = 'b67ba1be-378d-4c6b-9851-18a64f3a2c68';
const provisioningId = '49cb7803-7cfa-4549-9e0d-487e94c7561e';
const publicKey = generateKeyPairSync('rsa', { modulusLength: 3072 }).publicKey.export({ format: 'jwk' });
function fixture() {
  const keyId = `https://koreconfigsa.vault.azure.net/keys/${ISSUER_KEY_NAME}/${'a'.repeat(32)}`;
  const key: KeyVaultKey = { name: ISSUER_KEY_NAME, id: keyId, keyType: 'RSA',
    key: { kty: 'RSA', n: Buffer.from(publicKey.n!, 'base64url'), e: Buffer.from(publicKey.e!, 'base64url'), keyOps: ['sign', 'verify'] },
    properties: { vaultUrl: 'https://koreconfigsa.vault.azure.net', name: ISSUER_KEY_NAME, id: keyId,
      version: 'a'.repeat(32), enabled: false, exportable: false,
      tags: { provisioningId, issuer: 'sacbliquidityops@korenet.cloud', purpose: 'ledger-freeze-evidence-only' } } };
  const keys = { getKey: jest.fn<KeyClient['getKey']>().mockResolvedValue(key),
    getDeletedKey: jest.fn<KeyClient['getDeletedKey']>().mockRejectedValue({ statusCode: 404 }),
    createRsaKey: jest.fn<KeyClient['createRsaKey']>().mockResolvedValue(key),
    listPropertiesOfKeyVersions: jest.fn<() => AsyncIterable<KeyProperties>>()
      .mockImplementation(async function* () { yield key.properties; }) };
  const dependencies = { env: { EXECUTOR_TENANT_ID: tenantId,
    KORENET_APPROVAL_NONCE_TABLE_ENDPOINT: 'https://testonly.table.core.windows.net/',
    KORENET_APPROVAL_NONCE_TABLE_NAME: 'TestOnlyApprovalNonces' },
    keys, reservations: { createEntity: jest.fn<TableClient['createEntity']>().mockResolvedValue({}) },
    reportFailure: jest.fn<(event: Record<string, unknown>) => Promise<void>>().mockResolvedValue(undefined) };
  const input = { tenantId, issuer: 'sacbliquidityops@korenet.cloud', provisioningId, execute: true,
    executionIntentObject: { runbookId: LEDGER_FREEZE_ISSUER_KEY_ID,
      requestedAction: 'PROVISION_DISABLED_EVIDENCE_KEY', registryMutation: false, roleGrants: false } };
  return { key, keys, dependencies, input };
}

describe('dedicated evidence key provisioning', () => {
  test('catalog and packaging include the handler after existing executor gates', () => {
    const root = resolve(__dirname, '../../..');
    const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
    const dispatch = index.indexOf('} else if (runbookId === LEDGER_FREEZE_ISSUER_KEY_ID)');
    expect(dispatch).toBeGreaterThan(index.indexOf('if (!approvalDecision.allowed)'));
    expect(dispatch).toBeGreaterThan(index.indexOf('await checkPnrPreflight(loadPreflightConfigFromEnv())'));
    expect(dispatch).toBeGreaterThan(index.indexOf("reason: 'CONFIRMATION_PHRASE_MISMATCH'"));
    expect(dispatch).toBeGreaterThan(index.indexOf('if (registration?.disabledForExecution)'));
    expect(index).toContain('runbookId: LEDGER_FREEZE_ISSUER_KEY_ID,');
    for (const file of ['Tools/runbook-executor/Dockerfile', 'Scripts/deploy/stage-runbook-executor-context.ps1'])
      expect(readFileSync(resolve(root, file), 'utf8')).toContain(`${LEDGER_FREEZE_ISSUER_KEY_ID}.yaml`);
    expect(readFileSync(resolve(root, `config/runbooks/${LEDGER_FREEZE_ISSUER_KEY_ID}.yaml`), 'utf8'))
      .toContain('liveRegistrationVerified: false');
  });
  test('parameters bind the exact issuer and default to plan without operator receipts', () => {
    const { input } = fixture();
    const { execute, ...plan } = input;
    expect(execute).toBe(true);
    expect(ledgerFreezeIssuerKeySchema.parse(plan)).toMatchObject({
      issuer: 'sacbliquidityops@korenet.cloud', execute: false,
    });
    expect(() => ledgerFreezeIssuerKeySchema.parse({ ...input, issuer: 'acbliquidityops@korenet.cloud' })).toThrow();
    expect(() => ledgerFreezeIssuerKeySchema.parse({ ...input,
      executionIntentObject: { ...input.executionIntentObject, roleGrants: true } })).toThrow();
  });
  test('plan performs no Azure operations', async () => {
    const context = fixture(); context.input.execute = false;
    const result = await dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies);
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ status: 'PLAN_ONLY', keyCreated: false });
    expect(context.keys.getKey).not.toHaveBeenCalled();
    expect(context.dependencies.reservations.createEntity).not.toHaveBeenCalled();
  });
  test('creates disabled non-exportable RSA3072 sign/verify key once and verifies readback', async () => {
    const context = fixture(); context.keys.getKey.mockRejectedValueOnce({ statusCode: 404 });
    const result = await dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies);
    expect(context.keys.createRsaKey).toHaveBeenCalledWith(ISSUER_KEY_NAME, expect.objectContaining({
      enabled: false, exportable: false, keySize: 3072, keyOps: ['sign', 'verify'],
    }));
    expect(context.dependencies.reservations.createEntity.mock.invocationCallOrder[0]).toBeLessThan(context.keys.createRsaKey.mock.invocationCallOrder[0]!);
    expect(context.dependencies.reservations.createEntity).toHaveBeenCalledWith(expect.objectContaining({
      partitionKey: ISSUER_KEY_RESERVATION_PARTITION, rowKey: `${tenantId}:${ISSUER_KEY_NAME}`, tenantId,
    }));
    expect(ISSUER_KEY_RESERVATION_PARTITION).not.toBe('approval-envelope-v1');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ status: 'DISABLED_KEY_PROVISIONED',
      issuerEnrolled: false, signingAuthorityGranted: false, identityBindingVerified: false });
  });
  test('verified existing key is returned without rotation or new reservation', async () => {
    const context = fixture();
    const result = await dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies);
    expect(JSON.parse(result.stdoutTail).status).toBe('EXISTING_DISABLED_KEY_VERIFIED');
    expect(context.keys.createRsaKey).not.toHaveBeenCalled();
    expect(context.dependencies.reservations.createEntity).not.toHaveBeenCalled();
  });
  test.each(['enabled', 'exportable', 'issuer', 'provisioningId', 'operations', 'version', 'versionMetadata'])('refuses conflicting %s', async defect => {
    const context = fixture();
    if (defect === 'enabled') context.key.properties.enabled = true;
    if (defect === 'exportable') context.key.properties.exportable = true;
    if (defect === 'issuer') context.key.properties.tags!.issuer = 'another-issuer';
    if (defect === 'provisioningId') context.key.properties.tags!.provisioningId = 'another-operation';
    if (defect === 'operations') context.key.key!.keyOps!.push('decrypt');
    if (defect === 'versionMetadata') context.key.properties.version = undefined;
    if (defect === 'version') context.keys.listPropertiesOfKeyVersions.mockImplementation(async function* () {
      yield context.key.properties; yield context.key.properties;
    });
    await expect(dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies)).rejects.toThrow('NOT_STARTED');
    expect(context.keys.createRsaKey).not.toHaveBeenCalled();
    expect(context.dependencies.reportFailure).toHaveBeenCalledTimes(1);
  });
  test.each([403, 429, 500])('get failure %s never treated as missing', async statusCode => {
    const context = fixture(); context.keys.getKey.mockRejectedValue({ statusCode });
    await expect(dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies)).rejects.toThrow('NOT_STARTED');
    expect(context.keys.createRsaKey).not.toHaveBeenCalled();
  });
  test('soft-deleted key is not recovered or replaced', async () => {
    const context = fixture(); context.keys.getKey.mockRejectedValue({ statusCode: 404 });
    context.keys.getDeletedKey.mockResolvedValue(context.key);
    await expect(dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies)).rejects.toThrow('NOT_STARTED');
    expect(context.keys.createRsaKey).not.toHaveBeenCalled();
  });
  test.each([409, 403, 503])('reservation failure %s refuses creation', async statusCode => {
    const context = fixture(); context.keys.getKey.mockRejectedValue({ statusCode: 404 });
    context.dependencies.reservations.createEntity.mockRejectedValue({ statusCode });
    await expect(dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies)).rejects.toThrow('RESERVATION_UNKNOWN');
    expect(context.keys.createRsaKey).not.toHaveBeenCalled();
  });
  test('lost create response is unknown and never retried', async () => {
    const context = fixture(); context.keys.getKey.mockRejectedValue({ statusCode: 404 });
    context.keys.createRsaKey.mockRejectedValue(new Error('private driver data'));
    await expect(dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies)).rejects.toThrow('KEY_CREATION_UNKNOWN');
    expect(context.keys.createRsaKey).toHaveBeenCalledTimes(1);
    expect(JSON.stringify(context.dependencies.reportFailure.mock.calls)).not.toContain('private driver data');
  });
  test.each(['missing', 'changed'])('post-create %s readback remains unknown without another creation', async defect => {
    const context = fixture();
    context.keys.getKey.mockRejectedValueOnce({ statusCode: 404 });
    if (defect === 'missing') context.keys.getKey.mockRejectedValueOnce({ statusCode: 404 });
    else {
      const changedKey = generateKeyPairSync('rsa', { modulusLength: 3072 }).publicKey.export({ format: 'jwk' });
      context.keys.getKey.mockResolvedValueOnce({ ...context.key,
        key: { ...context.key.key!, n: Buffer.from(changedKey.n!, 'base64url') } });
    }
    await expect(dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies)).rejects.toThrow('KEY_CREATION_UNKNOWN');
    expect(context.keys.createRsaKey).toHaveBeenCalledTimes(1);
    expect(context.keys.getKey).toHaveBeenLastCalledWith(ISSUER_KEY_NAME, { version: 'a'.repeat(32) });
  });
  test.each(['tenant', 'extra', 'endpoint', 'tableName'])('invalid %s refuses all Azure access', async defect => {
    const context = fixture();
    if (defect === 'tenant') context.dependencies.env.EXECUTOR_TENANT_ID = 'wrong';
    if (defect === 'extra') Object.assign(context.input, { keyName: 'another-key' });
    if (defect === 'endpoint') context.dependencies.env.KORENET_APPROVAL_NONCE_TABLE_ENDPOINT = 'https://example.org/';
    if (defect === 'tableName') context.dependencies.env.KORENET_APPROVAL_NONCE_TABLE_NAME = '';
    await expect(dispatchLedgerFreezeIssuerKeyRunbook(context.input, correlationId, context.dependencies)).rejects.toThrow('NOT_STARTED');
    expect(context.keys.getKey).not.toHaveBeenCalled();
  });
});
