import { dispatchKorsPrerequisiteRepairRunbook, KORS_PREREQUISITE_REPAIR_RUNBOOK_ID as runbookId, repairTargets, RepairDependencies, validateRepairCredentials, repairKubectlConnectionArgs } from './korsPrerequisiteRepairRunbook';
import { ServiceBusAdministrationClient } from '@azure/service-bus';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

jest.mock('@azure/service-bus', () => ({
  ...jest.requireActual('@azure/service-bus'),
  ServiceBusAdministrationClient: jest.fn(),
}));

const correlationId = '9665592d-4dca-49c4-9af1-5554658926dd';
const phrase = `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
describe('kubectl runtime authentication', () => {
  test('workstation calls remain pinned to akskoreneet', () => {
    const readNamespace = jest.fn();
    expect(repairKubectlConnectionArgs({}, readNamespace)).toEqual(['--context', 'akskoreneet']);
    expect(readNamespace).not.toHaveBeenCalled();
  });
  test('executor pod uses in-cluster auth without an unprovisioned context or ambient kubeconfig', () => {
    expect(repairKubectlConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443',
      KUBECONFIG: '/tmp/other-cluster' }, () => 'korenet-copilot\n')).toEqual(['--kubeconfig=/dev/null']);
  });
  test.each([
    { KUBERNETES_SERVICE_HOST: '10.0.0.1' },
    { KUBERNETES_SERVICE_PORT: '443' },
  ])('partial pod environment fails closed', environment => {
    expect(() => repairKubectlConnectionArgs(environment, () => 'korenet-copilot')).toThrow();
  });
  test('unexpected namespace fails closed', () => {
    expect(() => repairKubectlConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' },
      () => 'default')).toThrow();
  });
  test('missing namespace mount fails closed', () => {
    expect(() => repairKubectlConnectionArgs({ KUBERNETES_SERVICE_HOST: '10.0.0.1', KUBERNETES_SERVICE_PORT: '443' },
      () => { throw new Error('Missing mount'); })).toThrow();
  });
});
const parameters = {
  expectedArgoRevision: 'c'.repeat(40), expectedServiceBusNamespace: 'korenet-servicebus-premium.servicebus.windows.net',
  acknowledgeSharedSecretConsumers: true,
  executionIntentObject: { runbookId, requestedAction: 'REPAIR_FOUR_KORS_PREREQUISITES', movesMoney: false, financialExecution: false, verificationOnly: false },
};
function fixture() {
  const graphKeys = ['MicrosoftGraph__TenantId', 'MicrosoftGraph__ClientId', 'MicrosoftGraph__ClientSecret'];
  let secret = { kind: 'Secret', metadata: { name: 'korenet-secrets', namespace: 'korenet', uid: 'secret-uid', resourceVersion: '1', generation: 1 }, data: {
    ...Object.fromEntries(graphKeys.map(key => [key, Buffer.from('test-only').toString('base64')])),
    ConnectionStrings__ServiceBus: 'b2xk', 'azure-servicebus-connection-string': 'b2xk', untouched: 'keep',
  } as Record<string, string> };
  const deployments = Object.fromEntries(repairTargets.map(([name, container]) => [name, {
    metadata: { name, namespace: 'korenet', uid: name, resourceVersion: '1', generation: 1 },
    spec: { replicas: 1, template: { spec: { containers: [{ name: container, image: 'unchanged', env: graphKeys.map(key => ({ name: key, value: 'old-reference' })) }] } } },
    status: { observedGeneration: 1, replicas: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 },
  }]));
  const baseline = structuredClone(deployments);
  const calls: Array<{ args: string[]; input?: string }> = [];
  let rolloutFailure = false;
  let concurrentChange = false;
  const dependencies: RepairDependencies = {
    readServiceBus: jest.fn(async () => 'TEST-ONLY-SENSITIVE-SOURCE'),
    validateCredentials: jest.fn(async () => undefined),
    kubectl: async (args, input) => {
      calls.push({ args, input });
      if (args.includes('application')) return JSON.stringify({ spec: { source: { targetRevision: parameters.expectedArgoRevision } } });
      if (args.includes('get') && args.includes('secret')) return JSON.stringify(secret);
      if (args.includes('get') && args.includes('deployment')) return JSON.stringify(deployments[args[4]!]);
      if (args.includes('--dry-run=server')) return 'validated';
      if (args.includes('replace')) {
        const proposed = JSON.parse(input!);
        if (proposed.metadata.resourceVersion !== secret.metadata.resourceVersion) throw new Error('Conflict');
        secret = proposed;
        secret.metadata.resourceVersion = String(Number(secret.metadata.resourceVersion) + 1);
        return 'replaced';
      }
      if (args.includes('patch')) {
        const deployment = deployments[args[4]!]!;
        const patch = JSON.parse(input!);
        if (patch[1].value !== deployment.metadata.resourceVersion) throw new Error('Conflict');
        deployment.spec.template = patch[4].value;
        deployment.metadata.resourceVersion = String(Number(deployment.metadata.resourceVersion) + 1);
        return 'patched';
      }
      if (args.includes('rollout')) {
        if (rolloutFailure) {
          if (concurrentChange) deployments['energy-credits']!.spec.template.spec.containers[0]!.image = 'operator-image';
          throw new Error('TEST-ONLY-SENSITIVE-SOURCE');
        }
        return 'ready';
      }
      throw new Error('Unexpected command');
    },
  };
  return { dependencies, calls, deployments, baseline, secret: () => secret,
    failRollout: (concurrent = false) => { rolloutFailure = true; concurrentChange = concurrent; } };
}
test('dry-run validates credentials and every update without mutation', async () => {
  const state = fixture();
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, '', runbookId, parameters, state.dependencies);
  expect(result.status).toBe('COMPLETED');
  expect(state.deployments).toEqual(state.baseline);
  expect(state.calls.filter(call => call.args.includes('--dry-run=server'))).toHaveLength(5);
  expect(state.calls.some(call => call.args.includes('rollout'))).toBe(false);
  expect(JSON.stringify(result)).not.toContain('TEST-ONLY-SENSITIVE-SOURCE');
});
test.each([{ execute: 'true' }, { namespace: 'default' }, { acknowledgeSharedSecretConsumers: false }])('rejects scope or parameter changes %j', async extra => {
  const state = fixture();
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, ...extra }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('rejects execution without exact confirmation before any reads', async () => {
  const state = fixture();
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, '', runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.calls).toHaveLength(0);
});
test('applies only two secret aliases and four reference repairs, preserving images', async () => {
  const state = fixture();
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('COMPLETED');
  expect(state.secret().data.untouched).toBe('keep');
  expect(state.secret().data.ConnectionStrings__ServiceBus).toBe(Buffer.from('TEST-ONLY-SENSITIVE-SOURCE').toString('base64'));
  expect(state.calls.filter(call => call.args.includes('rollout'))).toHaveLength(4);
  for (const deployment of Object.values(state.deployments)) expect(deployment.spec.template.spec.containers[0]!.image).toBe('unchanged');
  expect(state.calls.every(call => !call.args.join(' ').includes('TEST-ONLY-SENSITIVE-SOURCE'))).toBe(true);
});
test('credential failure is redacted and precedes dry-run or mutation', async () => {
  const state = fixture();
  state.dependencies.validateCredentials = async () => { throw new Error('TEST-ONLY-SENSITIVE-SOURCE'); };
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(JSON.stringify(result)).not.toContain('TEST-ONLY-SENSITIVE-SOURCE');
  expect(state.calls.some(call => call.args.includes('patch') || call.args.includes('replace'))).toBe(false);
});
test('rollout failure restores secret and template without exposing errors', async () => {
  const state = fixture();
  state.failRollout();
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('restored-configuration');
  expect(state.secret().data.ConnectionStrings__ServiceBus).toBe('b2xk');
  expect(state.deployments['energy-credits']!.spec.template).toEqual(state.baseline['energy-credits']!.spec.template);
  expect(JSON.stringify(result)).not.toContain('TEST-ONLY-SENSITIVE-SOURCE');
});
test('rollback refuses a concurrent operator image change', async () => {
  const state = fixture();
  state.failRollout(true);
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.stdoutTail).toContain('incomplete-or-concurrent-change');
  expect(state.deployments['energy-credits']!.spec.template.spec.containers[0]!.image).toBe('operator-image');
});

test('missing Graph value fails before Key Vault access', async () => {
  const state = fixture();
  state.secret().data.MicrosoftGraph__ClientSecret = '';
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, parameters, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.dependencies.readServiceBus).not.toHaveBeenCalled();
});
test.each(['Running', 'Terminating'])('active Argo operation %s blocks all changes', async phase => {
  const state = fixture();
  state.dependencies.kubectl = jest.fn(async () => JSON.stringify({ spec: { source: { targetRevision: parameters.expectedArgoRevision } }, status: { operationState: { phase } } }));
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, parameters, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.dependencies.readServiceBus).not.toHaveBeenCalled();
});
test('Argo revision mismatch blocks all changes', async () => {
  const state = fixture();
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, expectedArgoRevision: 'd'.repeat(40) }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.dependencies.readServiceBus).not.toHaveBeenCalled();
});
test('any server dry-run failure prevents Secret and deployment mutation', async () => {
  const state = fixture();
  const original = state.dependencies.kubectl;
  state.dependencies.kubectl = async (args, input) => {
    if (args.includes('--dry-run=server') && args.includes('patch')) throw new Error('server rejection');
    return original(args, input);
  };
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.secret().data.ConnectionStrings__ServiceBus).toBe('b2xk');
  expect(state.deployments).toEqual(state.baseline);
});
test('zero replicas are not activated', async () => {
  const state = fixture();
  state.deployments['energy-credits']!.spec.replicas = 0;
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.calls.some(call => call.args.includes('replace'))).toBe(false);
});
test('incomplete availability rolls back rather than claiming success', async () => {
  const state = fixture();
  state.deployments['energy-credits']!.status.availableReplicas = 0;
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(result.stdoutTail).toContain('verification');
  for (const [name] of repairTargets) expect(state.deployments[name]!.spec.template).toEqual(state.baseline[name]!.spec.template);
});
test('concurrent Secret data is never overwritten by rollback', async () => {
  const state = fixture();
  const original = state.dependencies.kubectl;
  state.dependencies.kubectl = async (args, input) => {
    if (args.includes('rollout')) {
      state.secret().data.untouched = 'operator-change';
      throw new Error('rollout failure');
    }
    return original(args, input);
  };
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.stdoutTail).toContain('incomplete-or-concurrent-change');
  expect(state.secret().data.untouched).toBe('operator-change');
});
test('concurrent template change before apply is refused', async () => {
  const state = fixture();
  const original = state.dependencies.kubectl;
  state.dependencies.kubectl = async (args, input) => {
    const output = await original(args, input);
    if (args.includes('replace') && !args.includes('--dry-run=server')) state.deployments['energy-credits']!.spec.template.spec.containers[0]!.image = 'operator-image';
    return output;
  };
  const result = await dispatchKorsPrerequisiteRepairRunbook(correlationId, phrase, runbookId, { ...parameters, execute: true }, state.dependencies);
  expect(result.status).toBe('FAILED');
  expect(state.deployments['energy-credits']!.spec.template.spec.containers[0]!.image).toBe('operator-image');
});

describe('credential validation uses real SDK parsing and read-only network operations', () => {
  const graph = ['c44685be-fd01-4433-a3b6-c46d3e11b82c', '806affba-91cf-427b-b5bd-2442e24b4961', 'test-only-graph-secret'];
  const connection = `Endpoint=sb://${parameters.expectedServiceBusNamespace}/;SharedAccessKeyName=test-only;SharedAccessKey=dGVzdC1vbmx5`;
  const originalFetch = global.fetch;
  const getNamespaceProperties = jest.fn();
  beforeEach(() => {
    global.fetch = jest.fn(async () => new Response(JSON.stringify({ token_type: 'Bearer', access_token: 'test-only-token' }), { status: 200 }));
    getNamespaceProperties.mockReset().mockResolvedValue({});
    (ServiceBusAdministrationClient as jest.Mock).mockImplementation(() => ({ getNamespaceProperties }));
  });
  afterEach(() => { global.fetch = originalFetch; });
  test('valid source requests a Graph token and reads namespace properties', async () => {
    await validateRepairCredentials(graph, connection, parameters.expectedServiceBusNamespace);
    expect(global.fetch).toHaveBeenCalledTimes(1);
    expect(getNamespaceProperties).toHaveBeenCalledTimes(1);
  });
  test.each(['not-a-connection-string', 'Endpoint=sb://otherbus.servicebus.windows.net/;SharedAccessKeyName=test;SharedAccessKey=dGVzdA==', connection + ';EntityPath=business-messages'])('rejects invalid, wrong namespace, or entity-scoped source %s', async value => {
    await expect(validateRepairCredentials(graph, value, parameters.expectedServiceBusNamespace)).rejects.toThrow();
    expect(global.fetch).not.toHaveBeenCalled();
    expect(getNamespaceProperties).not.toHaveBeenCalled();
  });
  test('Graph authentication failure blocks bus access', async () => {
    global.fetch = jest.fn(async () => new Response('test-only-sensitive-error', { status: 401 }));
    await expect(validateRepairCredentials(graph, connection, parameters.expectedServiceBusNamespace)).rejects.toThrow('Graph authentication failed');
    expect(getNamespaceProperties).not.toHaveBeenCalled();
  });
  test('Service Bus authentication failure propagates to dispatcher refusal', async () => {
    getNamespaceProperties.mockRejectedValue(new Error('authentication failure'));
    await expect(validateRepairCredentials(graph, connection, parameters.expectedServiceBusNamespace)).rejects.toThrow();
  });
});
test('executor exposes the handler through the governed registry and dispatch', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  expect(source).toContain('runbookId: KORS_PREREQUISITE_REPAIR_RUNBOOK_ID');
  expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_KORS_PREREQUISITE_REPAIR', false)");
  expect(source).toContain('await dispatchKorsPrerequisiteRepairRunbook(corrId, confirmationPhrase, runbookId, parameters)');
});