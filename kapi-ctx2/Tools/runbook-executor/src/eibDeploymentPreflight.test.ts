import { stringify } from 'yaml';
import { EIB_CREDENTIAL_SETTINGS, EibDeploymentInputs } from './eibDeploymentProposal';
import {
  EibSecretProviderClassMetadata, EibServiceAccountMetadata, validateEibDeploymentPreflight,
} from './eibDeploymentPreflight';

const CLIENT = '48218790-6d69-48b3-8352-9b102693509d';
const TENANT = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
function fixture() {
  const input: EibDeploymentInputs = {
    correlationId: CLIENT,
    image: `korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:${'a'.repeat(64)}`,
    serviceAccount: 'test-eib-account', secretProviderClass: 'test-eib-provider',
    serviceBusNamespace: 'test-eib.servicebus.windows.net',
    credentialReferences: Object.fromEntries(EIB_CREDENTIAL_SETTINGS.map((key) =>
      [key, { name: 'test-runtime', key }])) as EibDeploymentInputs['credentialReferences'],
  };
  const serviceAccount: EibServiceAccountMetadata = {
    apiVersion: 'v1', kind: 'ServiceAccount', metadata: {
      name: input.serviceAccount, namespace: 'default',
      annotations: { 'azure.workload.identity/client-id': CLIENT },
    },
  };
  const provider: EibSecretProviderClassMetadata = {
    apiVersion: 'secrets-store.csi.x-k8s.io/v1', kind: 'SecretProviderClass',
    metadata: { name: input.secretProviderClass, namespace: 'default' },
    spec: {
      provider: 'azure', parameters: {
        clientID: CLIENT, tenantId: TENANT, keyvaultName: 'test-vault',
        usePodIdentity: 'false', useVMManagedIdentity: 'false',
        objects: stringify({ array: EIB_CREDENTIAL_SETTINGS.map((key) => stringify({
          objectName: `test-${key}`, objectAlias: key, objectType: 'secret',
        })) }),
      },
      secretObjects: [{ secretName: 'test-runtime', type: 'Opaque',
        data: EIB_CREDENTIAL_SETTINGS.map((key) => ({ key, objectName: key })) }],
    },
  };
  return { input, serviceAccount, provider };
}
type Fixture = ReturnType<typeof fixture>;
function validate(sample: Fixture) {
  return validateEibDeploymentPreflight(sample.input, sample.serviceAccount, sample.provider);
}
function expectBlocked(sample: Fixture, code: string) {
  const result = validate(sample);
  expect(result.metadataReferencesVerified).toBe(false);
  expect(result.status).toBe('NOT_VERIFIED');
  expect(result.findings).toEqual(expect.arrayContaining([expect.objectContaining({ code })]));
  return result;
}

describe('EIB metadata-only deployment preflight', () => {
  it.each(['key', 'cert'])('does not accept a public %s object as API or HMAC secret material', (objectType) => {
    const sample = fixture();
    sample.provider.spec.parameters.objects = stringify({
      array: EIB_CREDENTIAL_SETTINGS.map((key) => stringify({
        objectName: `test-${key}`, objectAlias: key, objectType,
      })),
    });
    expectBlocked(sample, 'CSI_CREDENTIAL_OBJECT_TYPE_UNSUPPORTED');
  });

  it('retains redacted trace metadata when the proposal input is invalid', () => {
    const sample = fixture();
    const result = validateEibDeploymentPreflight(null as unknown as EibDeploymentInputs,
      sample.serviceAccount, sample.provider);
    expect(result.metadataReferencesVerified).toBe(false);
    expect(result.correlationId).toMatch(/^[a-f0-9-]{36}$/i);
    expect(result.causationId).toBe(result.correlationId);
    expect(Number.isFinite(Date.parse(result.timestampUtc))).toBe(true);
    expect(result.eventType).toBe('eib.metadata_preflight.rejected');
  });

  it('verifies complete supplied metadata without execution or external-readiness claims', () => {
    const sample = fixture();
    const before = JSON.stringify(sample);
    const result = validate(sample);
    expect(result).toMatchObject({ metadataReferencesVerified: true, findings: [],
      status: 'METADATA_REFERENCES_VERIFIED', proposalOnly: true, registered: false,
      executable: false, executionAttempted: false, bankAuthenticationVerified: false,
      secretExistenceVerified: false, accessRightsVerified: false, federationVerified: false,
      bankConfigurationEnabledVerified: false, bankReadinessVerified: false,
      correlationId: CLIENT, causationId: CLIENT, eventType: 'eib.rollout.proposal.prepared' });
    expect(Number.isFinite(Date.parse(result.timestampUtc!))).toBe(true);
    expect(JSON.stringify(sample)).toBe(before);
    expect(result).not.toHaveProperty('deploymentReady');
    expect(result).not.toHaveProperty('resources');
  });

  it.each(['serviceAccount', 'provider'] as const)('rejects %s namespace mismatch', (target) => {
    const sample = fixture();
    sample[target].metadata.namespace = 'korenet';
    expectBlocked(sample, target === 'provider' ? 'SPC_REFERENCE_MISMATCH' : 'SERVICE_ACCOUNT_REFERENCE_MISMATCH');
  });
  it.each(['serviceAccount', 'provider'] as const)('rejects %s name mismatch', (target) => {
    const sample = fixture();
    sample[target].metadata.name = 'different';
    expectBlocked(sample, target === 'provider' ? 'SPC_REFERENCE_MISMATCH' : 'SERVICE_ACCOUNT_REFERENCE_MISMATCH');
  });
  it.each(['serviceAccount', 'provider'] as const)('requires %s namespace explicitly', (target) => {
    const sample = fixture();
    Reflect.deleteProperty(sample[target].metadata, 'namespace');
    expectBlocked(sample, target === 'provider' ? 'SPC_METADATA_INVALID' : 'SERVICE_ACCOUNT_METADATA_INVALID');
  });
  it.each([undefined, '', 'not-a-uuid'])('rejects missing/malformed client annotation: %s', (value) => {
    const sample = fixture();
    Object.assign(sample.serviceAccount.metadata.annotations!, { 'azure.workload.identity/client-id': value });
    expectBlocked(sample, value === undefined ? 'SERVICE_ACCOUNT_METADATA_INVALID' : 'WORKLOAD_IDENTITY_CLIENT_ID_INVALID');
  });
  it('rejects absent client annotation', () => {
    const sample = fixture();
    sample.serviceAccount.metadata.annotations = {};
    expectBlocked(sample, 'WORKLOAD_IDENTITY_CLIENT_ID_INVALID');
  });
  it.each([undefined, '', 'not-a-uuid', TENANT])('rejects missing/mismatched SPC client id: %s', (value) => {
    const sample = fixture();
    sample.provider.spec.parameters.clientID = value;
    expectBlocked(sample, value === TENANT ? 'WORKLOAD_IDENTITY_CLIENT_ID_MISMATCH' : 'WORKLOAD_IDENTITY_CLIENT_ID_INVALID');
  });
  it.each([undefined, '', 'bad', CLIENT])('rejects missing/mismatched tenant: %s', (value) => {
    const sample = fixture();
    sample.provider.spec.parameters.tenantId = value;
    expectBlocked(sample, 'TENANT_MISMATCH');
  });
  it('rejects contradictory ServiceAccount tenant metadata', () => {
    const sample = fixture();
    sample.serviceAccount.metadata.annotations!['azure.workload.identity/tenant-id'] = CLIENT;
    expectBlocked(sample, 'TENANT_MISMATCH');
  });
  it('requires the explicit azure provider', () => {
    const sample = fixture();
    sample.provider.spec.provider = 'other';
    expectBlocked(sample, 'AZURE_PROVIDER_REQUIRED');
  });
  it.each([
    ['usePodIdentity', 'true'], ['useVMManagedIdentity', 'true'],
    ['usePodIdentity', 'False'], ['userAssignedIdentityID', CLIENT],
    ['useWorkloadIdentity', 'false'],
  ])('rejects legacy/ambiguous identity parameter %s=%s', (key, value) => {
    const sample = fixture();
    Object.assign(sample.provider.spec.parameters, { [key]: value });
    expectBlocked(sample, 'LEGACY_OR_UNSUPPORTED_IDENTITY');
  });
  it('reports unsupported hydration as requiring separate evidence', () => {
    const sample = fixture();
    sample.provider.spec.secretObjects = [];
    const result = expectBlocked(sample, 'CSI_REFERENCE_NOT_VERIFIED_OTHER_HYDRATION_EVIDENCE_REQUIRED');
    expect(result.findings.map((finding) => finding.setting)).toEqual([...EIB_CREDENTIAL_SETTINGS]);
  });
  it('rejects a legacy PodIdentity binding label', () => {
    const sample = fixture();
    sample.serviceAccount.metadata.labels = { aadpodidbinding: 'legacy-binding' };
    expectBlocked(sample, 'LEGACY_OR_UNSUPPORTED_IDENTITY');
  });
  it('uses the validated input snapshot instead of rereading untrusted accessors', () => {
    const sample = fixture();
    let reads = 0;
    Object.defineProperty(sample.input, 'correlationId', {
      enumerable: true,
      get: () => { reads += 1; return reads === 1 ? CLIENT : 'private-person@example.invalid'; },
    });
    const result = validate(sample);
    expect(result.metadataReferencesVerified).toBe(true);
    expect(result.correlationId).toBe(CLIENT);
    expect(reads).toBe(1);
    expect(JSON.stringify(result)).not.toContain('private-person');
  });
  it.each(['secretName', 'key', 'objectName'])('rejects a missing CSI %s binding', (field) => {
    const sample = fixture();
    const secret = sample.provider.spec.secretObjects![0];
    if (field === 'secretName') secret.secretName = 'other-secret';
    else Object.assign(secret.data[0], { [field]: 'not-declared' });
    expectBlocked(sample, field === 'objectName' ? 'CSI_OBJECT_DECLARATION_MISSING'
      : 'CSI_REFERENCE_NOT_VERIFIED_OTHER_HYDRATION_EVIDENCE_REQUIRED');
  });
  it.each(['secret', 'key'])('rejects duplicate sync %s mappings', (target) => {
    const sample = fixture();
    const secret = sample.provider.spec.secretObjects![0];
    if (target === 'secret') sample.provider.spec.secretObjects!.push(structuredClone(secret));
    else secret.data.push({ ...secret.data[0], objectName: EIB_CREDENTIAL_SETTINGS[1] });
    expectBlocked(sample, 'CSI_SYNC_MAPPING_DUPLICATE');
  });
  it.each(['alias', 'source'])('rejects duplicate object %s declarations', (target) => {
    const sample = fixture();
    sample.provider.spec.parameters.objects = stringify({ array: [
      stringify({ objectName: 'source', objectAlias: 'alias', objectType: 'secret' }),
      stringify({ objectName: target === 'source' ? 'source' : 'other',
        objectAlias: target === 'alias' ? 'alias' : 'other', objectType: 'secret' }),
    ] });
    expectBlocked(sample, 'CSI_OBJECT_DECLARATION_DUPLICATE');
  });
  it('requires the alias rather than the source name when an alias is declared', () => {
    const sample = fixture();
    sample.provider.spec.secretObjects![0].data[0].objectName = `test-${EIB_CREDENTIAL_SETTINGS[0]}`;
    expectBlocked(sample, 'CSI_OBJECT_DECLARATION_MISSING');
  });
  it('supports explicitly declared object names without aliases', () => {
    const sample = fixture();
    sample.provider.spec.parameters.objects = stringify({ array: EIB_CREDENTIAL_SETTINGS.map((key) =>
      stringify({ objectName: key, objectType: 'secret' })) });
    expect(validate(sample).metadataReferencesVerified).toBe(true);
  });
  it.each(['array: [', 'array: []', 'array: null', 'array: [null]',
    'array: []\narray: []', 'array: &items [*items]',
    stringify({ array: ['objectName: source\nobjectName: other\nobjectType: secret'] }),
    stringify({ array: ['objectName: ['] }),
  ])('rejects malformed or ambiguous YAML #%#', (objects) => {
    const sample = fixture();
    sample.provider.spec.parameters.objects = objects;
    expectBlocked(sample, 'CSI_OBJECTS_INVALID');
  });
  it('does not reuse identical shared Secret names from another namespace', () => {
    const sample = fixture();
    sample.provider.metadata.namespace = 'korenet';
    expectBlocked(sample, 'SPC_REFERENCE_MISMATCH');
  });
  it.each([null, [], 'private-person@example.invalid', 42, {}])('guards untrusted root input #%#', (input) => {
    const sample = fixture();
    sample.input = input as EibDeploymentInputs;
    const result = expectBlocked(sample, 'INPUT_INVALID');
    expect(result.correlationId).toMatch(/^[a-f0-9-]{36}$/i);
    expect(JSON.stringify(result)).not.toContain('private-person');
  });
  it.each(['serviceAccount', 'provider'] as const)('guards untrusted %s objects', (target) => {
    const sample = fixture();
    Object.assign(sample, { [target]: null });
    expectBlocked(sample, target === 'provider' ? 'SPC_METADATA_INVALID' : 'SERVICE_ACCOUNT_METADATA_INVALID');
  });
  it.each(['input', 'serviceAccount', 'provider'] as const)('rejects secret value payload on %s without leaking', (target) => {
    const sample = fixture();
    Object.assign(sample[target], { data: { password: 'private-person@example.invalid' } });
    const result = expectBlocked(sample, target === 'input' ? 'INPUT_INVALID'
      : target === 'provider' ? 'SPC_METADATA_INVALID' : 'SERVICE_ACCOUNT_METADATA_INVALID');
    expect(JSON.stringify(result)).not.toContain('private-person');
    expect(JSON.stringify(result)).not.toContain('password');
  });
  it('does not echo annotations, YAML errors, inline values, or arbitrary PII', () => {
    const sample = fixture();
    sample.serviceAccount.metadata.annotations!['private-note'] = 'private-person@example.invalid';
    expect(JSON.stringify(validate(sample))).not.toContain('private-person');
    sample.provider.spec.parameters.objects = 'array: [private-person@example.invalid';
    expect(JSON.stringify(expectBlocked(sample, 'CSI_OBJECTS_INVALID'))).not.toContain('private-person');
    Object.assign(sample.input.credentialReferences.EIB_WEBHOOK_SECRET, { value: 'private-person@example.invalid' });
    expect(JSON.stringify(expectBlocked(sample, 'INPUT_INVALID'))).not.toContain('private-person');
  });
});