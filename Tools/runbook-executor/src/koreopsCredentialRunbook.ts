import { createHmac, randomBytes, randomUUID } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { SecretClient } from '@azure/keyvault-secrets';
import { z } from 'zod';
import type { NcdPortalRolloutResult } from './ncdPortalRolloutRunbook';

export const KOREOPS_CREDENTIAL_RUNBOOK_ID = 'RB-KOREOPS-CREDENTIAL-PROVISION-001';
const vaultUrl = 'https://koreconfigsa.vault.azure.net';
const owner = 'koreops-readonly';
export const koreopsCredentialParametersSchema = z.object({
  execute: z.boolean().default(false),
  tokenLifetimeMinutes: z.number().int().min(15).max(1440).default(60),
  executionIntentObject: z.object({
    runbookId: z.literal(KOREOPS_CREDENTIAL_RUNBOOK_ID),
    requestedAction: z.literal('PROVISION_DEDICATED_KOREOPS_CREDENTIALS'),
    movesMoney: z.literal(false),
  }).strict(),
}).strict();

type SecretMetadata = { name: string; version?: string; tags?: Record<string, string> };
export type KoreopsCredentialStore = {
  find: (correlationId: string) => Promise<SecretMetadata[]>;
  write: (name: string, value: string, tags: Record<string, string>, expiresOn?: Date) => Promise<SecretMetadata>;
};

function store(): KoreopsCredentialStore {
  const client = new SecretClient(vaultUrl, new DefaultAzureCredential(), {
    retryOptions: { maxRetries: 0 },
  });
  return {
    find: async correlationId => {
      const found: SecretMetadata[] = [];
      for await (const properties of client.listPropertiesOfSecrets({ abortSignal: AbortSignal.timeout(20000) })) {
        if (properties.tags?.owner === owner && properties.tags?.correlationId === correlationId)
          found.push({ name: properties.name, tags: properties.tags });
      }
      return found;
    },
    write: async (name, value, tags, expiresOn) => {
      const secret = await client.setSecret(name, value, {
        tags, enabled: true, expiresOn, contentType: 'application/vnd.korenet.koreops-credential',
        abortSignal: AbortSignal.timeout(20000),
      });
      return { name: secret.name, version: secret.properties.version, tags: secret.properties.tags };
    },
  };
}

export async function dispatchKoreopsCredentialRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, suppliedStore?: KoreopsCredentialStore,
): Promise<NcdPortalRolloutResult> {
  const parsed = koreopsCredentialParametersSchema.safeParse(parameters);
  const references: Array<{ purpose: string; name: string; version: string }> = [];
  const attemptedNames: string[] = [];
  const result = (ok: boolean, detail: string, additional: Record<string, unknown> = {}): NcdPortalRolloutResult => ({
    status: ok ? 'COMPLETED' : 'FAILED', exitCode: ok ? 0 : 1, stderrTail: ok ? '' : detail,
    stdoutTail: JSON.stringify({ correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
      eventType: 'KOREOPS_CREDENTIAL_PROVISION_RESULT', runbookId, detail, vaultUrl, references,
      attemptedNames, valuesDisclosed: false, workloadsChanged: false, databaseChanged: false, ...additional }),
  });
  if (runbookId !== KOREOPS_CREDENTIAL_RUNBOOK_ID || !z.string().uuid().safeParse(correlationId).success || !parsed.success)
    return result(false, 'Invalid credential provisioning parameters');
  if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
    return result(false, 'Confirmation mismatch');
  if (!parsed.data.execute)
    return result(true, 'DRY_RUN: plan only; no random credentials generated and no Key Vault access', {
      purposes: ['jwt-signing-key', 'aes256-key', 'mcp-bearer'], tokenLifetimeMinutes: parsed.data.tokenLifetimeMinutes,
    });
  try {
    const vault = suppliedStore ?? store();
    const previous = await vault.find(correlationId);
    if (previous.length)
      return result(false, 'Prior issuance exists for this correlation; reconcile recorded references before retrying; no new secrets created', {
        existingNames: previous.map(secret => secret.name),
      });
    const issuanceId = randomUUID().replace(/-/g, '');
    const now = Math.floor(Date.now() / 1000);
    const expires = now + parsed.data.tokenLifetimeMinutes * 60;
    const jwtKey = randomBytes(64).toString('base64');
    const aesKey = randomBytes(32).toString('base64');
    const header = Buffer.from(JSON.stringify({ alg: 'HS256', typ: 'JWT' })).toString('base64url');
    const payload = Buffer.from(JSON.stringify({
      iss: 'korenet.cloud', aud: 'api.korenet.cloud', sub: 'mcp-koreops', scope: 'koreops.read',
      iat: now, nbf: now, exp: expires, jti: randomUUID(),
    })).toString('base64url');
    const signature = createHmac('sha256', Buffer.from(jwtKey, 'utf8')).update(`${header}.${payload}`).digest('base64url');
    const issued = [
      { purpose: 'jwt-signing-key', value: jwtKey, expiresOn: undefined },
      { purpose: 'aes256-key', value: aesKey, expiresOn: undefined },
      { purpose: 'mcp-bearer', value: `${header}.${payload}.${signature}`, expiresOn: new Date(expires * 1000) },
    ];
    for (const item of issued) {
      const name = `koreops-${issuanceId}-${item.purpose}`;
      attemptedNames.push(name);
      const saved = await vault.write(name, item.value, { owner, correlationId, issuanceId, purpose: item.purpose }, item.expiresOn);
      if (saved.name !== name || !saved.version) throw new Error('Secret version not verified');
      references.push({ purpose: item.purpose, name, version: saved.version });
    }
    const backendBinding = `koreops-${issuanceId}-backend`;
    const mcpBinding = `koreops-${issuanceId}-mcp`;
    const binding = (name: string, purposes: string[]) => ({
      apiVersion: 'secrets-store.csi.x-k8s.io/v1', kind: 'SecretProviderClass',
      metadata: { name, namespace: 'korenet-copilot', annotations: { 'korenet.cloud/correlation-id': correlationId } },
      spec: {
        provider: 'azure',
        parameters: {
          usePodIdentity: 'false', clientID: 'ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72',
          keyvaultName: 'koreconfigsa', tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
          objects: 'array:\n' + references.filter(reference => purposes.includes(reference.purpose))
            .map(reference => `  - |\n    objectName: ${reference.name}\n    objectType: secret\n    objectVersion: ${reference.version}\n    objectAlias: ${reference.purpose}\n`).join(''),
        },
        secretObjects: [{ secretName: name, type: 'Opaque', data: purposes.map(purpose => ({ objectName: purpose, key: purpose })) }],
      },
    });
    return result(true, 'Created dedicated credentials in Key Vault; bindings and authenticated verification remain separate', {
      issuanceId, bearerExpiresAt: new Date(expires * 1000).toISOString(),
      encryptionRotation: 'No automatic rotation; preserve keys required to decrypt retained records',
      bindingManifests: [binding(backendBinding, ['jwt-signing-key', 'aes256-key']), binding(mcpBinding, ['mcp-bearer'])],
      rolloutReferences: {
        jwt: { name: backendBinding, key: 'jwt-signing-key' }, encryption: { name: backendBinding, key: 'aes256-key' },
        bearer: { name: mcpBinding, key: 'mcp-bearer' },
      },
      requiredCsiMounts: [backendBinding, mcpBinding].map(name => ({
        volume: { name, csi: { driver: 'secrets-store.csi.k8s.io', readOnly: true, volumeAttributes: { secretProviderClass: name } } },
        volumeMount: { name, mountPath: `/mnt/secrets-store/${name}`, readOnly: true },
      })),
      bindingStatus: 'PREPARED_NOT_APPLIED: verify CSI identity access, apply bindings and mount on respective consumers through approved runbook',
    });
  } catch {
    return result(false, 'Credential issuance failed or returned ambiguously; retain and reconcile attempted names; no automatic deletion or shared-key rotation');
  }
}