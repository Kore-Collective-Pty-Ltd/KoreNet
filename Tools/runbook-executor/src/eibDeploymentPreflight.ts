import { randomUUID } from 'node:crypto';
import { parseDocument } from 'yaml';
import { z } from 'zod';
import {
  EIB_CREDENTIAL_SETTINGS, EibDeploymentInputs, prepareEibDeploymentProposal,
} from './eibDeploymentProposal';

const TENANT_ID = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const uuid = z.string().uuid();
const name = z.string().min(1).max(253);
const metadata = z.object({
  name, namespace: name, annotations: z.record(z.string()).optional(),
  labels: z.record(z.string()).optional(),
});
const serviceAccountSchema = z.object({
  apiVersion: z.literal('v1'), kind: z.literal('ServiceAccount'), metadata,
}).strict();
const providerSchema = z.object({
  apiVersion: z.literal('secrets-store.csi.x-k8s.io/v1'),
  kind: z.literal('SecretProviderClass'), metadata,
  spec: z.object({
    provider: z.string(),
    parameters: z.object({
      clientID: z.string().optional(), tenantId: z.string().optional(),
      keyvaultName: name, objects: z.string().min(1).max(131072),
      usePodIdentity: z.string().optional(), useVMManagedIdentity: z.string().optional(),
      userAssignedIdentityID: z.string().optional(), useWorkloadIdentity: z.string().optional(),
      cloudName: z.string().optional(),
    }).strict(),
    secretObjects: z.array(z.object({
      secretName: name, type: z.literal('Opaque'),
      data: z.array(z.object({ key: name, objectName: name }).strict()).min(1).max(256),
    }).strict()).max(256).optional(),
  }).strict(),
}).strict();

export type EibServiceAccountMetadata = z.infer<typeof serviceAccountSchema>;
export type EibSecretProviderClassMetadata = z.infer<typeof providerSchema>;
export type EibMetadataFindingCode =
  | 'INPUT_INVALID' | 'SERVICE_ACCOUNT_METADATA_INVALID' | 'SPC_METADATA_INVALID'
  | 'SERVICE_ACCOUNT_REFERENCE_MISMATCH' | 'SPC_REFERENCE_MISMATCH'
  | 'WORKLOAD_IDENTITY_CLIENT_ID_INVALID' | 'WORKLOAD_IDENTITY_CLIENT_ID_MISMATCH'
  | 'TENANT_MISMATCH' | 'AZURE_PROVIDER_REQUIRED' | 'LEGACY_OR_UNSUPPORTED_IDENTITY'
  | 'CSI_OBJECTS_INVALID' | 'CSI_OBJECT_DECLARATION_DUPLICATE'
  | 'CSI_SYNC_MAPPING_DUPLICATE' | 'CSI_REFERENCE_NOT_VERIFIED_OTHER_HYDRATION_EVIDENCE_REQUIRED'
  | 'CSI_OBJECT_DECLARATION_MISSING' | 'CSI_CREDENTIAL_OBJECT_TYPE_UNSUPPORTED';
export type EibMetadataFinding = Readonly<{
  code: EibMetadataFindingCode;
  setting?: typeof EIB_CREDENTIAL_SETTINGS[number];
}>;

const inputSchema = z.object({
  correlationId: uuid, image: z.string(), serviceAccount: z.string(),
  secretProviderClass: z.string(), serviceBusNamespace: z.string(),
  credentialReferences: z.object(Object.fromEntries(EIB_CREDENTIAL_SETTINGS.map((setting) =>
    [setting, z.object({ name: z.string(), key: z.string() }).strict()]))).strict(),
}).strict();
const declarationSchema = z.object({
  objectName: name, objectAlias: name.optional(),
  objectType: z.enum(['secret', 'key', 'cert']), objectVersion: z.string().optional(),
}).strict();

function parseYaml(text: string): unknown {
  const document = parseDocument(text, { uniqueKeys: true });
  if (document.errors.length || document.warnings.length) throw new Error('CSI_OBJECTS_INVALID');
  return document.toJS({ maxAliasCount: 0 }) as unknown;
}

function declarations(text: string): z.infer<typeof declarationSchema>[] {
  const outer = z.object({ array: z.array(z.string().min(1).max(16384)).min(1).max(256) })
    .strict().parse(parseYaml(text));
  return outer.array.map((entry) => declarationSchema.parse(parseYaml(entry)));
}

export function validateEibDeploymentPreflight(
  input: EibDeploymentInputs,
  serviceAccount: EibServiceAccountMetadata,
  secretProviderClass: EibSecretProviderClassMetadata,
) {
  const findings: EibMetadataFinding[] = [];
  const fallbackCorrelation = randomUUID();
  const checkedAt = new Date().toISOString();
  let proposal: ReturnType<typeof prepareEibDeploymentProposal> | undefined;
  let validatedInput: EibDeploymentInputs;
  const result = () => ({
    correlationId: proposal?.correlationId ?? fallbackCorrelation,
    causationId: proposal?.causationId ?? fallbackCorrelation,
    timestampUtc: proposal?.timestampUtc ?? checkedAt,
    eventType: proposal?.eventType ?? 'eib.metadata_preflight.rejected',
    status: findings.length === 0 ? 'METADATA_REFERENCES_VERIFIED' as const : 'NOT_VERIFIED' as const,
    metadataReferencesVerified: findings.length === 0,
    proposalOnly: true as const,
    registered: false as const,
    executable: false as const,
    executionAttempted: false as const,
    bankAuthenticationVerified: false as const,
    secretExistenceVerified: false as const,
    accessRightsVerified: false as const,
    bankConfigurationEnabledVerified: false as const,
    federationVerified: false as const,
    bankReadinessVerified: false as const,
    findings,
  });
  try {
    validatedInput = inputSchema.parse(input) as EibDeploymentInputs;
    proposal = prepareEibDeploymentProposal(validatedInput);
  } catch {
    findings.push({ code: 'INPUT_INVALID' });
    return result();
  }
  let account: EibServiceAccountMetadata;
  let provider: EibSecretProviderClassMetadata;
  try {
    account = serviceAccountSchema.parse(serviceAccount);
  } catch {
    findings.push({ code: 'SERVICE_ACCOUNT_METADATA_INVALID' });
    return result();
  }
  try {
    provider = providerSchema.parse(secretProviderClass);
  } catch {
    findings.push({ code: 'SPC_METADATA_INVALID' });
    return result();
  }
  if (account.metadata.namespace !== 'default' || account.metadata.name !== validatedInput.serviceAccount) {
    findings.push({ code: 'SERVICE_ACCOUNT_REFERENCE_MISMATCH' });
  }
  if (provider.metadata.namespace !== 'default' || provider.metadata.name !== validatedInput.secretProviderClass) {
    findings.push({ code: 'SPC_REFERENCE_MISMATCH' });
  }
  const parameters = provider.spec.parameters;
  const annotations = account.metadata.annotations;
  const clientId = annotations?.['azure.workload.identity/client-id'];
  if (!uuid.safeParse(clientId).success || !uuid.safeParse(parameters.clientID).success) {
    findings.push({ code: 'WORKLOAD_IDENTITY_CLIENT_ID_INVALID' });
  } else if (clientId?.toLowerCase() !== parameters.clientID?.toLowerCase()) {
    findings.push({ code: 'WORKLOAD_IDENTITY_CLIENT_ID_MISMATCH' });
  }
  const accountTenant = annotations?.['azure.workload.identity/tenant-id'];
  if (parameters.tenantId?.toLowerCase() !== TENANT_ID
    || (accountTenant !== undefined && accountTenant.toLowerCase() !== TENANT_ID)) {
    findings.push({ code: 'TENANT_MISMATCH' });
  }
  if (provider.spec.provider !== 'azure') findings.push({ code: 'AZURE_PROVIDER_REQUIRED' });
  if ((parameters.usePodIdentity !== undefined && parameters.usePodIdentity !== 'false')
    || (parameters.useVMManagedIdentity !== undefined && parameters.useVMManagedIdentity !== 'false')
    || (parameters.userAssignedIdentityID !== undefined && parameters.userAssignedIdentityID !== '')
    || (parameters.useWorkloadIdentity !== undefined && parameters.useWorkloadIdentity !== 'true')
    || Object.keys(annotations ?? {}).some((key) => key.startsWith('aadpodidbinding'))
    || Object.keys(account.metadata.labels ?? {}).some((key) => key.startsWith('aadpodidbinding'))) {
    findings.push({ code: 'LEGACY_OR_UNSUPPORTED_IDENTITY' });
  }
  let objects: ReturnType<typeof declarations>;
  try {
    objects = declarations(parameters.objects);
  } catch {
    findings.push({ code: 'CSI_OBJECTS_INVALID' });
    return result();
  }
  const mountedNames = new Set<string>();
  const mountedTypes = new Map<string, string>();
  const sourceObjects = new Set<string>();
  for (const object of objects) {
    const mountedName = object.objectAlias ?? object.objectName;
    const source = JSON.stringify([object.objectType, object.objectName]);
    if (mountedNames.has(mountedName) || sourceObjects.has(source)) {
      findings.push({ code: 'CSI_OBJECT_DECLARATION_DUPLICATE' });
    }
    mountedNames.add(mountedName);
    mountedTypes.set(mountedName, object.objectType);
    sourceObjects.add(source);
  }
  const syncedSecrets = new Set<string>();
  const mappings = new Map<string, number>();
  const mappingObjects = new Map<string, string>();
  for (const secret of provider.spec.secretObjects ?? []) {
    if (syncedSecrets.has(secret.secretName)) findings.push({ code: 'CSI_SYNC_MAPPING_DUPLICATE' });
    syncedSecrets.add(secret.secretName);
    for (const mapping of secret.data) {
      const reference = JSON.stringify([secret.secretName, mapping.key]);
      const count = (mappings.get(reference) ?? 0) + 1;
      mappings.set(reference, count);
      mappingObjects.set(reference, mapping.objectName);
      if (count > 1) findings.push({ code: 'CSI_SYNC_MAPPING_DUPLICATE' });
      if (!mountedNames.has(mapping.objectName)) findings.push({ code: 'CSI_OBJECT_DECLARATION_MISSING' });
    }
  }
  for (const setting of EIB_CREDENTIAL_SETTINGS) {
    const reference = validatedInput.credentialReferences[setting];
    if (!mappings.has(JSON.stringify([reference.name, reference.key]))) {
      findings.push({ code: 'CSI_REFERENCE_NOT_VERIFIED_OTHER_HYDRATION_EVIDENCE_REQUIRED', setting });
    } else {
      const objectName = mappingObjects.get(JSON.stringify([reference.name, reference.key]));
      if (objectName && mountedTypes.has(objectName) && mountedTypes.get(objectName) !== 'secret') {
        findings.push({ code: 'CSI_CREDENTIAL_OBJECT_TYPE_UNSUPPORTED', setting });
      }
    }
  }
  return result();
}