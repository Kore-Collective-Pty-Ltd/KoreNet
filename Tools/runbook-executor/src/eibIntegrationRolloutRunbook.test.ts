import { stringify } from 'yaml';
import { EIB_CREDENTIAL_SETTINGS, EIB_DEPLOYMENT_NAME, EIB_DEPLOYMENT_PROPOSAL_ID } from './eibDeploymentProposal';
import {
  canonicalEibJson, dispatchEibIntegrationRolloutRunbookAsync, EibIntegrationRolloutInput,
  EibKubectlResult, EibKubectlRunner, hashEibIntegrationRolloutManifest,
  renderEibIntegrationRolloutManifest,
} from './eibIntegrationRolloutRunbook';

const CORRELATION = '48218790-6d69-48b3-8352-9b102693509d';
const CLUSTER = '58218790-6d69-48b3-8352-9b102693509d';
const DEPLOYMENT = '68218790-6d69-48b3-8352-9b102693509d';
const SERVICE = '78218790-6d69-48b3-8352-9b102693509d';
const SET = '88218790-6d69-48b3-8352-9b102693509d';
const PODS = ['98218790-6d69-48b3-8352-9b102693509d', 'a8218790-6d69-48b3-8352-9b102693509d'];
const ok = (value: unknown): EibKubectlResult => ({ exitCode: 0, stdout: value === undefined ? '' : JSON.stringify(value) });

function fixture() {
  const input: EibIntegrationRolloutInput = {
    correlationId: CORRELATION, image: `korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:${'a'.repeat(64)}`,
    serviceAccount: 'test-eib-account', secretProviderClass: 'test-eib-provider',
    serviceBusNamespace: 'test-eib.servicebus.windows.net',
    credentialReferences: Object.fromEntries(EIB_CREDENTIAL_SETTINGS.map((key) =>
      [key, { name: 'test-runtime', key }])) as EibIntegrationRolloutInput['credentialReferences'],
    executionIntentObject: { runbookId: EIB_DEPLOYMENT_PROPOSAL_ID, movesMoney: false,
      requestedAction: 'DEPLOY_ISOLATED_EIB_SERVICE' },
    expectedClusterUid: CLUSTER, manifestSha256: 'b'.repeat(64),
    provenance: { image: `korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:${'a'.repeat(64)}`,
      sourceSnapshotSha256: 'c'.repeat(64), reviewReceiptSha256: 'd'.repeat(64) }, execute: true,
  };
  input.manifestSha256 = hashEibIntegrationRolloutManifest(input);
  const account = { apiVersion: 'v1', kind: 'ServiceAccount', metadata: {
    name: input.serviceAccount, namespace: 'default', annotations: { 'azure.workload.identity/client-id': CORRELATION },
  } };
  const provider = { apiVersion: 'secrets-store.csi.x-k8s.io/v1', kind: 'SecretProviderClass',
    metadata: { name: input.secretProviderClass, namespace: 'default' }, spec: {
      provider: 'azure', parameters: { clientID: CORRELATION,
        tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', keyvaultName: 'test-vault',
        objects: stringify({ array: EIB_CREDENTIAL_SETTINGS.map((key) => stringify({ objectName: key, objectType: 'secret' })) }),
      }, secretObjects: [{ secretName: 'test-runtime', type: 'Opaque',
        data: EIB_CREDENTIAL_SETTINGS.map((key) => ({ key, objectName: key })) }],
    } };
  const manifests = renderEibIntegrationRolloutManifest(input);
  const objects = new Map<string, Record<string, unknown>>();
  const owner = (kind: string, uid: string) => ({ kind, uid, controller: true });
  const pod = (uid: string) => ({ metadata: { uid, ownerReferences: [owner('ReplicaSet', SET)] },
    spec: { containers: [{ name: EIB_DEPLOYMENT_NAME, image: input.image }] },
    status: { conditions: [{ type: 'Ready', status: 'True' }],
      containerStatuses: [{ name: EIB_DEPLOYMENT_NAME, image: input.image, ready: true }] } });
  let override: ((args: readonly string[], stdin?: string) => EibKubectlResult | undefined) | undefined;
  const runner: jest.MockedFunction<EibKubectlRunner> = jest.fn(async (fullArgs, options) => {
    const args = fullArgs.slice(2);
    const special = override?.(args, options.stdin);
    if (special) return special;
    if (args[0] === 'get') {
      if (args[1] === 'namespace') return ok({ apiVersion: 'v1', kind: 'Namespace', metadata: { name: 'kube-system', uid: CLUSTER } });
      if (args[1] === 'serviceaccount') return ok(account);
      if (args[1] === 'secretproviderclass') return ok(provider);
      if (args[1] === 'deployment' || args[1] === 'service') return ok(objects.get(args[1]));
      if (args[1] === 'replicasets') return ok({ items: [{ metadata: { uid: SET, ownerReferences: [owner('Deployment', DEPLOYMENT)] } }] });
      if (args[1] === 'pods') return ok({ items: PODS.map(pod) });
      if (args[1] === 'endpointslices') return ok({ items: [{ metadata: { namespace: 'default',
        labels: { 'kubernetes.io/service-name': EIB_DEPLOYMENT_NAME }, ownerReferences: [owner('Service', SERVICE)] },
      ports: [{ port: 8080, protocol: 'TCP' }], endpoints: PODS.map((uid, index) => ({
        addresses: [`10.0.0.${index + 1}`], conditions: { ready: true },
        targetRef: { kind: 'Pod', namespace: 'default', uid },
      })) }] });
      if (args[1] === '--raw') return args[2].endsWith('/health') ? { exitCode: 0, stdout: 'Healthy' } : ok({
        service: 'EmiratesIslamicBank.Module', status: 'configured', bankAuthenticationChecked: false,
        configuration: { bankApis: true, webhookSigning: true, errorPublisher: true, webhookReplayStore: true },
      });
    }
    if (args[0] === 'create') {
      if (args.includes('--dry-run=server')) return ok(manifests);
      const resource = JSON.parse(options.stdin!) as { kind: string; metadata: Record<string, unknown>; spec: unknown };
      const deployed = { ...resource, metadata: { ...resource.metadata,
        uid: resource.kind === 'Deployment' ? DEPLOYMENT : SERVICE, resourceVersion: '1', generation: 1 },
      status: { observedGeneration: 1, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 } };
      objects.set(resource.kind.toLowerCase(), deployed);
      return ok(deployed);
    }
    if (args[0] === 'rollout') return { exitCode: 0, stdout: 'successfully rolled out' };
    if (args[0] === 'delete') {
      objects.delete(args[2].includes('/deployments/') ? 'deployment' : 'service');
      return ok({ kind: 'Status', status: 'Success' });
    }
    throw new Error('Unexpected mocked command');
  });
  const gate = jest.fn(async () => true);
  return { input, account, provider, manifests, objects, runner, gate,
    override: (callback: NonNullable<typeof override>) => { override = callback; },
    run: () => dispatchEibIntegrationRolloutRunbookAsync(input, { kubectl: runner, beforeCommit: gate }),
    mutations: () => runner.mock.calls.filter(([args]) => args.includes('delete') || (args.includes('create') && !args.includes('--dry-run=server'))),
  };
}

describe('isolated EIB first-install native rollout', () => {
  it.each([
    (input: Record<string, unknown>) => { input.namespace = 'korenet'; },
    (input: Record<string, unknown>) => { input.execute = 'true'; },
    (input: Record<string, unknown>) => { delete input.provenance; },
    (input: Record<string, unknown>) => { input.manifestSha256 = 'A'.repeat(64); },
    (input: Record<string, unknown>) => { input.manifestSha256 = 'e'.repeat(64); },
    (input: Record<string, unknown>) => { input.expectedClusterUid = 'wrong'; },
    (input: Record<string, unknown>) => { input.executionIntentObject = { movesMoney: false }; },
    (input: Record<string, unknown>) => { input.provenance = { image: 'other' }; },
    (input: Record<string, unknown>) => { input.credentialReferences = { inline: 'private-token' }; },
  ])('rejects invalid or unbound input offline #%#', async (change) => {
    const sample = fixture();
    change(sample.input as unknown as Record<string, unknown>);
    const result = await sample.run();
    expect(result.status).toBe('REJECTED');
    expect(sample.runner).not.toHaveBeenCalled();
    expect(JSON.stringify(result)).not.toContain('private-token');
  });
  it('canonicalizes nested objects with sorted keys, retaining array order', () => {
    expect(canonicalEibJson({ zebra: [{ two: 2, one: 1 }], alpha: true }))
      .toBe('{"alpha":true,"zebra":[{"one":1,"two":2}]}');
    expect(() => canonicalEibJson({ bad: undefined })).toThrow();
  });
  it('renders only the exact isolated resources without forwarding extended inputs', () => {
    const sample = fixture();
    expect(sample.manifests.items.map((item) => [item.kind, item.metadata.name, item.metadata.namespace]))
      .toEqual([['Deployment', EIB_DEPLOYMENT_NAME, 'default'], ['Service', EIB_DEPLOYMENT_NAME, 'default']]);
    expect(hashEibIntegrationRolloutManifest(sample.input)).toBe(sample.input.manifestSha256);
    expect(JSON.stringify(sample.manifests)).not.toContain('sourceSnapshotSha256');
  });
  it('defaults execute=false to metadata reads only', async () => {
    const sample = fixture();
    Reflect.deleteProperty(sample.input, 'execute');
    expect((await sample.run()).status).toBe('METADATA_VERIFIED_NO_EXECUTION');
    expect(sample.runner.mock.calls.every(([args]) => args[2] === 'get' && !args.includes('--raw'))).toBe(true);
    expect(sample.gate).not.toHaveBeenCalled();
  });
  it('rejects a different cluster identity', async () => {
    const sample = fixture(); sample.input.expectedClusterUid = DEPLOYMENT;
    expect((await sample.run()).code).toBe('CLUSTER_UID_MISMATCH');
    expect(sample.mutations()).toHaveLength(0);
  });
  it('rejects inconsistent reference metadata', async () => {
    const sample = fixture(); sample.provider.spec.parameters.clientID = CLUSTER;
    expect((await sample.run()).code).toBe('REFERENCE_METADATA_NOT_VERIFIED');
    expect(sample.mutations()).toHaveLength(0);
  });
  it.each(['deployment', 'service'])('rejects preexisting %s as an unsupported update', async (kind) => {
    const sample = fixture(); sample.objects.set(kind, { kind });
    expect((await sample.run()).code).toBe('UPDATE_UNSUPPORTED_REVIEWED_BASELINE_REQUIRED');
    expect(sample.mutations()).toHaveLength(0);
  });
  it('requires an explicit beforeCommit callback for live work', async () => {
    const sample = fixture();
    expect((await dispatchEibIntegrationRolloutRunbookAsync(sample.input, { kubectl: sample.runner })).code).toBe('BEFORE_COMMIT_REFUSED');
    expect(sample.runner.mock.calls.some(([args]) => args.includes('create'))).toBe(false);
  });
  it('honors a gate refusal before server dry-run', async () => {
    const sample = fixture(); sample.gate.mockResolvedValue(false);
    expect((await sample.run()).code).toBe('BEFORE_COMMIT_REFUSED');
    expect(sample.mutations()).toHaveLength(0);
  });
  it.each(['rejected', 'wrong-count', 'changed-image'])('blocks %s server dry-run before mutation', async (mode) => {
    const sample = fixture(); sample.override((args) => {
      if (!args.includes('--dry-run=server')) return undefined;
      if (mode === 'rejected') return { exitCode: 1, stdout: '', stderr: 'private-token' };
      const changed = structuredClone(sample.manifests);
      if (mode === 'wrong-count') changed.items.pop();
      else changed.items[0].spec.template!.spec.containers[0].image = 'wrong';
      return ok(changed);
    });
    expect((await sample.run()).status).toBe('REJECTED');
    expect(sample.mutations()).toHaveLength(0);
  });
  it('rechecks targets and metadata after server dry-run', async () => {
    const sample = fixture(); sample.override((args) => {
      if (args.includes('--dry-run=server')) { sample.provider.spec.parameters.keyvaultName = 'changed'; return ok(sample.manifests); }
      return undefined;
    });
    expect((await sample.run()).code).toBe('IDENTITY_METADATA_CHANGED');
    expect(sample.mutations()).toHaveLength(0);
  });
  it.each(['timeout', 'throw', 'malformed', 'missing-uid', 'wrong-uid', 'wrong-correlation'])
    ('retains unknown create outcome without retry or cleanup: %s', async (mode) => {
      const sample = fixture(); sample.override((args) => {
        if (args[0] !== 'create' || args.includes('--dry-run=server')) return undefined;
        if (mode === 'throw') throw new Error('private-token');
        if (mode === 'timeout') return { exitCode: null, stdout: '', outcomeUnknown: true };
        if (mode === 'malformed') return { exitCode: 0, stdout: '{' };
        return ok({ kind: 'Deployment', metadata: { name: EIB_DEPLOYMENT_NAME, namespace: 'default',
          uid: mode === 'wrong-uid' ? 'not-uid' : mode === 'missing-uid' ? undefined : DEPLOYMENT,
          resourceVersion: '1', annotations: { 'korenet.cloud/correlation-id': 'wrong' },
          labels: { 'korenet.cloud/eib-rollout': CORRELATION } } });
      });
      const result = await sample.run();
      expect(result.status).toBe('OUTCOME_UNKNOWN');
      expect(sample.mutations()).toHaveLength(1);
      expect(JSON.stringify(result)).not.toContain('private-token');
    });
  it('successfully verifies two owned Ready replicas, slices, health and configuration', async () => {
    const sample = fixture(); const result = await sample.run();
    expect(result).toMatchObject({ status: 'COMPLETED', correlationId: CORRELATION,
      movesMoney: false, secretValuesRead: false, bankAuthenticationVerified: false,
      provenanceExternallyVerified: false, provenanceBinding: 'OPERATOR_BOUND_CLAIMS_ONLY',
      created: [{ kind: 'Deployment', uid: DEPLOYMENT }, { kind: 'Service', uid: SERVICE }] });
    expect(sample.mutations()).toHaveLength(2);
    expect(sample.runner.mock.calls.filter(([args]) => args.includes('--raw'))).toHaveLength(4);
    expect(sample.runner.mock.calls.every(([args, options]) => !args.includes('apply') && !args.includes('secrets')
      && options.timeoutMs <= 130_000 && options.maxBuffer === 2 * 1024 * 1024)).toBe(true);
  });
  it.each(['endpoint-owner', 'pods', 'generation', 'readiness'])('fails and conditionally cleans up on %s failure', async (mode) => {
    const sample = fixture(); sample.override((args) => {
      if (!sample.objects.has('service')) return undefined;
      if (mode === 'endpoint-owner' && args[1] === 'endpointslices') return ok({ items: [{
        metadata: { namespace: 'default', labels: { 'kubernetes.io/service-name': EIB_DEPLOYMENT_NAME },
          ownerReferences: [{ kind: 'Service', uid: DEPLOYMENT, controller: true }] }, ports: [], endpoints: [],
      }] });
      if (mode === 'pods' && args[1] === 'pods') return ok({ items: [] });
      if (mode === 'generation' && args[1] === 'deployment') {
        const current = structuredClone(sample.objects.get('deployment'))!;
        current.status = { observedGeneration: 0, replicas: 2, updatedReplicas: 2, readyReplicas: 2, availableReplicas: 2 };
        return ok(current);
      }
      if (mode === 'readiness' && args[0] === 'get' && args[1] === '--raw') return ok({ status: 'unconfigured' });
      return undefined;
    });
    const result = await sample.run(); expect(result.status).toBe('FAILED_CLEANED_UP');
    const deletes = sample.runner.mock.calls.filter(([args]) => args.includes('delete'));
    expect(deletes).toHaveLength(2);
    for (const [args, options] of deletes) {
      expect(args).toContain('--raw');
      expect(JSON.parse(options.stdin!).preconditions).toEqual({
        uid: args.some((arg) => arg.includes('/deployments/')) ? DEPLOYMENT : SERVICE, resourceVersion: '1',
      });
    }
  });
  it.each(['uid', 'correlation'])('does not delete objects whose %s changed', async (mode) => {
    const sample = fixture(); sample.override((args) => {
      if (args[0] === 'rollout') {
        const service = sample.objects.get('service')!;
        const changed = service.metadata as Record<string, unknown>;
        if (mode === 'uid') changed.uid = CLUSTER;
        else changed.annotations = { 'korenet.cloud/correlation-id': CLUSTER };
        return { exitCode: 1, stdout: '' };
      }
      return undefined;
    });
    expect((await sample.run()).status).toBe('PARTIAL_FAILURE_REQUIRES_RECONCILIATION');
    expect(sample.runner.mock.calls.some(([args]) => args.includes('delete'))).toBe(false);
  });
  it('does not mutate cleanup after gate withdrawal', async () => {
    const sample = fixture(); sample.override((args) => args[0] === 'rollout' ? { exitCode: 1, stdout: '' } : undefined);
    sample.gate.mockResolvedValueOnce(true).mockResolvedValueOnce(true).mockResolvedValueOnce(true).mockResolvedValue(false);
    expect(await sample.run()).toMatchObject({ status: 'PARTIAL_FAILURE_REQUIRES_RECONCILIATION',
      code: 'ROLLOUT_NOT_READY', cleanupCode: 'BEFORE_COMMIT_REFUSED' });
    expect(sample.runner.mock.calls.some(([args]) => args.includes('delete'))).toBe(false);
  });
  it('never cleans up after an ambiguous second create', async () => {
    const sample = fixture(); sample.override((args, stdin) => args[0] === 'create'
      && !args.includes('--dry-run=server') && JSON.parse(stdin!).kind === 'Service'
      ? { exitCode: null, stdout: '', outcomeUnknown: true } : undefined);
    expect((await sample.run()).status).toBe('OUTCOME_UNKNOWN');
    expect(sample.runner.mock.calls.some(([args]) => args.includes('delete'))).toBe(false);
  });
  it('rechecks the gate before each create and preserves objects if cleanup is refused', async () => {
    const sample = fixture();
    sample.gate.mockResolvedValueOnce(true).mockResolvedValueOnce(true).mockResolvedValue(false);
    const result = await sample.run();
    expect(result.status).toBe('PARTIAL_FAILURE_REQUIRES_RECONCILIATION');
    expect(sample.mutations()).toHaveLength(1);
    expect(result.created).toEqual([{ kind: 'Deployment', uid: DEPLOYMENT }]);
  });
  it('cleans up only the Deployment on definitive second-create rejection', async () => {
    const sample = fixture(); sample.override((args, stdin) => args[0] === 'create'
      && !args.includes('--dry-run=server') && JSON.parse(stdin!).kind === 'Service'
      ? { exitCode: 1, stdout: JSON.stringify({ kind: 'Status', status: 'Failure', reason: 'Forbidden' }) } : undefined);
    const result = await sample.run();
    expect(result.status).toBe('FAILED_CLEANED_UP');
    expect(result.cleanedUp).toEqual([{ kind: 'Deployment', uid: DEPLOYMENT }]);
  });
  it.each(['failure', 'timeout', 'throw'])('reports explicit cleanup %s without blind retry', async (mode) => {
    const sample = fixture(); sample.override((args) => {
      if (args[0] === 'rollout') return { exitCode: 1, stdout: '' };
      if (args[0] !== 'delete') return undefined;
      if (mode === 'throw') throw new Error('private-token');
      return mode === 'timeout' ? { exitCode: null, stdout: '', outcomeUnknown: true } : { exitCode: 1, stdout: '' };
    });
    expect((await sample.run()).status).toBe(mode === 'failure'
      ? 'PARTIAL_FAILURE_REQUIRES_RECONCILIATION' : 'OUTCOME_UNKNOWN');
    expect(sample.runner.mock.calls.filter(([args]) => args.includes('delete'))).toHaveLength(1);
  });
});