import { createHash, createPublicKey } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { KeyClient, type KeyVaultKey, type KeyProperties } from '@azure/keyvault-keys';
import { TableClient } from '@azure/data-tables';
import { z } from 'zod';

export const LEDGER_FREEZE_ISSUER_KEY_ID = 'RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001';
export const ISSUER_KEY_NAME = 'lf-evidence-sacbliquidityops';
export const ISSUER_KEY_RESERVATION_PARTITION = 'ledger-freeze-issuer-key-v1';
const vaultUrl = 'https://koreconfigsa.vault.azure.net';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const issuer = 'sacbliquidityops@korenet.cloud';
export const ledgerFreezeIssuerKeySchema = z.object({
  tenantId: z.literal(tenantId), issuer: z.literal(issuer), provisioningId: z.string().uuid(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(LEDGER_FREEZE_ISSUER_KEY_ID),
    requestedAction: z.literal('PROVISION_DISABLED_EVIDENCE_KEY'),
    registryMutation: z.literal(false), roleGrants: z.literal(false),
  }).strict(),
}).strict();

type KeyService = Pick<KeyClient, 'getKey' | 'getDeletedKey' | 'createRsaKey'> & {
  listPropertiesOfKeyVersions(name: string): AsyncIterable<KeyProperties>;
};
type FailureEvent = {
  correlationId: string; causationId: string; tenantId: string; timestampUtc: string;
  source: string; severity: 'HIGH'; eventType: string; outcome: string;
};
type Dependencies = {
  env: NodeJS.ProcessEnv;
  keys?: KeyService;
  reservations?: Pick<TableClient, 'createEntity'>;
  reportFailure(event: FailureEvent): Promise<void>;
};

function statusCode(error: unknown): number | undefined {
  return typeof error === 'object' && error !== null && 'statusCode' in error
    && typeof error.statusCode === 'number' ? error.statusCode : undefined;
}

function publicBinding(key: KeyVaultKey, provisioningId: string) {
  const material = key.key;
  if (!material?.n || !material.e || material.kty !== 'RSA' || key.name !== ISSUER_KEY_NAME
    || !key.id?.startsWith(`${vaultUrl}/keys/${ISSUER_KEY_NAME}/`)
    || !/^[a-f0-9]{32}$/.test(key.id.split('/').at(-1) ?? '')
    || key.properties.version !== key.id.split('/').at(-1)
    || key.properties.enabled !== false || key.properties.exportable !== false
    || key.properties.tags?.provisioningId !== provisioningId
    || key.properties.tags?.purpose !== 'ledger-freeze-evidence-only'
    || key.properties.tags?.issuer !== issuer
    || material.keyOps?.length !== 2 || !material.keyOps.includes('sign') || !material.keyOps.includes('verify'))
    throw new Error('Dedicated key properties or ownership markers differ');
  const publicKey = createPublicKey({ format: 'jwk', key: {
    kty: 'RSA', n: Buffer.from(material.n).toString('base64url'), e: Buffer.from(material.e).toString('base64url'),
  } });
  if (publicKey.asymmetricKeyDetails?.modulusLength !== 3072) throw new Error('RSA-3072 required');
  return { keyId: key.id,
    publicKeyFingerprintSha256: createHash('sha256').update(publicKey.export({ format: 'der', type: 'spki' })).digest('hex'),
    keyEnabled: false, identityBindingVerified: false, issuerEnrolled: false,
    signingAuthorityGranted: false, signatureChallengeVerified: false };
}

export async function dispatchLedgerFreezeIssuerKeyRunbook(input: unknown, correlationId: string, dependencies: Dependencies) {
  z.string().uuid().parse(correlationId);
  let outcome = 'NOT_STARTED';
  try {
    const request = ledgerFreezeIssuerKeySchema.parse(input);
    if (dependencies.env.EXECUTOR_TENANT_ID !== tenantId) throw new Error('Executor tenant mismatch');
    const common = { runbookId: LEDGER_FREEZE_ISSUER_KEY_ID, correlationId, tenantId, issuer,
      vaultUrl, keyName: ISSUER_KEY_NAME, provisioningId: request.provisioningId,
      registryMutation: false, roleGrants: false, executionSigningAuthorized: false };
    const result = (detail: Record<string, unknown>) => ({ status: 'COMPLETED', exitCode: 0, stderrTail: '',
      stdoutTail: JSON.stringify({ ...common, ...detail }) });
    if (!request.execute) return result({ status: 'PLAN_ONLY', keyCreated: false, keyInspected: false });
    const endpoint = new URL(z.string().url().parse(dependencies.env.KORENET_APPROVAL_NONCE_TABLE_ENDPOINT));
    if (endpoint.protocol !== 'https:' || !/^[a-z0-9]+\.table\.core\.windows\.net$/.test(endpoint.hostname)
      || endpoint.username || endpoint.password || endpoint.port || endpoint.search || endpoint.hash || endpoint.pathname !== '/')
      throw new Error('Approved Azure Table endpoint required');
    const tableName = z.string().regex(/^[A-Za-z][A-Za-z0-9]{2,62}$/)
      .parse(dependencies.env.KORENET_APPROVAL_NONCE_TABLE_NAME);
    const credential = new DefaultAzureCredential({ tenantId });
    const keys = dependencies.keys ?? new KeyClient(vaultUrl, credential, { retryOptions: { maxRetries: 0 } });
    const reservations = dependencies.reservations ?? new TableClient(endpoint.origin, tableName, credential,
      { retryOptions: { maxRetries: 0 } });
    let existing: KeyVaultKey | undefined;
    try { existing = await keys.getKey(ISSUER_KEY_NAME); }
    catch (error) { if (statusCode(error) !== 404) throw error; }
    const verifyVersion = async (key: KeyVaultKey) => {
      const binding = publicBinding(key, request.provisioningId);
      let versions = 0;
      for await (const version of keys.listPropertiesOfKeyVersions(ISSUER_KEY_NAME)) {
        if (++versions > 1 || version.id !== key.id) throw new Error('Unexpected additional key version');
      }
      if (versions !== 1) throw new Error('Key version cannot be reconciled');
      return binding;
    };
    if (existing) return result({ status: 'EXISTING_DISABLED_KEY_VERIFIED', keyCreated: false,
      ...await verifyVersion(existing) });
    let deleted = false;
    try { await keys.getDeletedKey(ISSUER_KEY_NAME); deleted = true; }
    catch (error) { if (statusCode(error) !== 404) throw error; }
    if (deleted) throw new Error('Soft-deleted key requires separate recovery');
    outcome = 'RESERVATION_UNKNOWN';
    await reservations.createEntity({ partitionKey: ISSUER_KEY_RESERVATION_PARTITION, rowKey: `${tenantId}:${ISSUER_KEY_NAME}`,
      tenantId, provisioningId: request.provisioningId, correlationId, createdAtUtc: new Date().toISOString(),
      purpose: 'ledger-freeze-evidence-only' });
    outcome = 'KEY_CREATION_UNKNOWN';
    const created = await keys.createRsaKey(ISSUER_KEY_NAME, {
      keySize: 3072, keyOps: ['sign', 'verify'], enabled: false, exportable: false,
      tags: { provisioningId: request.provisioningId, issuer, purpose: 'ledger-freeze-evidence-only' },
    });
    const createdBinding = publicBinding(created, request.provisioningId);
    const observed = await keys.getKey(ISSUER_KEY_NAME, { version: created.properties.version });
    const observedBinding = await verifyVersion(observed);
    if (createdBinding.keyId !== observedBinding.keyId
      || createdBinding.publicKeyFingerprintSha256 !== observedBinding.publicKeyFingerprintSha256)
      throw new Error('Key readback differs');
    return result({ status: 'DISABLED_KEY_PROVISIONED', keyCreated: true, ...observedBinding });
  } catch {
    await dependencies.reportFailure({ correlationId, causationId: correlationId, tenantId,
      timestampUtc: new Date().toISOString(), source: 'ledger-freeze-issuer-key', severity: 'HIGH',
      eventType: 'LEDGER_FREEZE_ISSUER_KEY_PROVISION_FAILED', outcome });
    throw new Error(`Issuer key provisioning ${outcome}; reconcile before retry; correlationId=${correlationId}`);
  }
}
