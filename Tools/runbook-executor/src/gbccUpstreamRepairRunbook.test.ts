import {
  GBCC_DESIRED_URL, GBCC_PREVIOUS_URL, GBCC_UPSTREAM_REPAIR_ID,
  GbccPatchOperation, GbccRepairClients, repairGbccUpstream,
} from './gbccUpstreamRepairRunbook';

const correlationId = '11111111-1111-4111-8111-111111111111';
const image = `korenetsacr.azurecr.io/mcp/gbcc@sha256:${'a'.repeat(64)}`;
function fixture() {
  let document = {
    metadata: { name: 'mcp-gbcc', namespace: 'korenet-copilot', uid: correlationId, resourceVersion: '10', generation: 10,
      annotations: {} as Record<string, string> },
    spec: { replicas: 1, template: { spec: { containers: [
      { name: 'sidecar', image: 'unchanged', env: [] as { name: string; value: string }[] },
      { name: 'mcp-gbcc', image, env: [{ name: 'OTHER', value: 'unchanged' }, { name: 'GBCC_API_URL', value: GBCC_PREVIOUS_URL }] },
    ] } } },
    status: { observedGeneration: 10, replicas: 1, readyReplicas: 1, updatedReplicas: 1, availableReplicas: 1 },
  };
  const parameters = {
    expectedDeploymentUid: correlationId, expectedGeneration: 10, expectedResourceVersion: '10', expectedCurrentImage: image,
    sourceSha: 'b'.repeat(40), verificationReceiptSha256: 'c'.repeat(64), execute: true,
    executionIntentObject: { runbookId: GBCC_UPSTREAM_REPAIR_ID, requestedAction: 'REPAIR_GBCC_MCP_UPSTREAM', movesMoney: false, setsCustomerVisible: true },
  };
  const clients = {
    authorize: jest.fn(async () => undefined),
    readDeployment: jest.fn(async () => structuredClone(document)),
    verifyBackend: jest.fn(async () => undefined), verifyMcpDashboard: jest.fn(async () => undefined),
    verifyAuditSink: jest.fn(async () => undefined), audit: jest.fn(async () => undefined),
    patchDeployment: jest.fn(async (operations: GbccPatchOperation[]) => {
      for (const operation of operations.filter(entry => entry.op === 'test')) {
        const actual = operation.path.split('/').slice(1).reduce<unknown>((value, key) => (value as Record<string, unknown>)[key], document);
        expect(actual).toEqual(operation.value);
      }
      const replacement = operations.filter(entry => entry.op === 'replace');
      expect(replacement).toHaveLength(1);
      expect(replacement[0].path).toBe('/spec/template/spec/containers/1/env/1/value');
      document.spec.template.spec.containers[1].env[1].value = String(replacement[0].value);
      document.metadata.generation++;
      document.metadata.resourceVersion = String(Number(document.metadata.resourceVersion) + 1);
      document.status.observedGeneration = document.metadata.generation;
    }),
    waitForRollout: jest.fn(async () => undefined),
  } satisfies GbccRepairClients;
  return { parameters, clients, document, replace: (next: typeof document) => { document = next; } };
}

test('dry run reads and validates backend without mutation or audit writes', async () => {
  const { parameters, clients } = fixture();
  expect(await repairGbccUpstream({ ...parameters, execute: false }, correlationId, clients)).toEqual({ mode: 'DRY_RUN', changed: false });
  expect(clients.verifyBackend).toHaveBeenCalledTimes(1);
  expect(clients.patchDeployment).not.toHaveBeenCalled();
  expect(clients.audit).not.toHaveBeenCalled();
});

test('patch changes only the named container URL and verifies rollout and MCP', async () => {
  const { parameters, clients, document } = fixture();
  expect(await repairGbccUpstream(parameters, correlationId, clients)).toEqual({ mode: 'EXECUTE', changed: true });
  expect(document.spec.template.spec.containers[1].env[1].value).toBe(GBCC_DESIRED_URL);
  expect(document.spec.template.spec.containers[0].image).toBe('unchanged');
  expect(clients.authorize).toHaveBeenCalledTimes(2);
  expect(clients.verifyMcpDashboard).toHaveBeenCalledTimes(1);
});

test.each(['authorization', 'audit', 'backend', 'baseline', 'gitops', 'unhealthy', 'duplicate', 'parameters'])('%s fails closed before patch', async reason => {
  const { parameters, clients, document } = fixture();
  if (reason === 'authorization') clients.authorize.mockRejectedValue(new Error('denied'));
  if (reason === 'audit') clients.verifyAuditSink.mockRejectedValue(new Error('unavailable'));
  if (reason === 'backend') clients.verifyBackend.mockRejectedValue(new Error('unavailable'));
  if (reason === 'baseline') parameters.expectedGeneration++;
  if (reason === 'gitops') document.metadata.annotations['argocd.argoproj.io/tracking-id'] = 'owner';
  if (reason === 'unhealthy') document.status.readyReplicas = 0;
  if (reason === 'duplicate') document.spec.template.spec.containers[1].env.push({ name: 'GBCC_API_URL', value: GBCC_PREVIOUS_URL });
  const input = reason === 'parameters' ? { ...parameters, namespace: 'other' } : parameters;
  await expect(repairGbccUpstream(input, correlationId, clients)).rejects.toThrow();
  expect(clients.patchDeployment).not.toHaveBeenCalled();
});

test('already desired verifies without patch or restart', async () => {
  const { parameters, clients, document } = fixture();
  document.spec.template.spec.containers[1].env[1].value = GBCC_DESIRED_URL;
  expect(await repairGbccUpstream(parameters, correlationId, clients)).toEqual({ mode: 'EXECUTE', changed: false });
  expect(clients.patchDeployment).not.toHaveBeenCalled();
  expect(clients.waitForRollout).not.toHaveBeenCalled();
});

test('failed MCP verification restores configuration but never claims service recovery', async () => {
  const { parameters, clients, document } = fixture();
  clients.verifyMcpDashboard.mockRejectedValue(new Error('unavailable'));
  await expect(repairGbccUpstream(parameters, correlationId, clients)).rejects.toThrow('CONFIGURATION_RESTORED');
  expect(document.spec.template.spec.containers[1].env[1].value).toBe(GBCC_PREVIOUS_URL);
  expect(clients.patchDeployment).toHaveBeenCalledTimes(2);
});

test('unknown patch outcome is reconciled without repeating the patch', async () => {
  const { parameters, clients } = fixture();
  const apply = clients.patchDeployment.getMockImplementation()!;
  clients.patchDeployment.mockImplementationOnce(async operations => { await apply(operations); throw new Error('timeout'); });
  expect(await repairGbccUpstream(parameters, correlationId, clients)).toEqual({ mode: 'EXECUTE', changed: true });
  expect(clients.patchDeployment).toHaveBeenCalledTimes(1);
});

test('concurrent spec changes refuse rollback instead of overwriting another operator', async () => {
  const { parameters, clients, document } = fixture();
  clients.verifyMcpDashboard.mockImplementation(async () => {
    document.spec.template.spec.containers[0].image = 'concurrent';
    throw new Error('unavailable');
  });
  await expect(repairGbccUpstream(parameters, correlationId, clients)).rejects.toThrow('CONCURRENT_CHANGE');
  expect(clients.patchDeployment).toHaveBeenCalledTimes(1);
});

test('rejected authorization is sent to the audit client without deployment changes', async () => {
  const { parameters, clients } = fixture();
  clients.authorize.mockRejectedValue(new Error('denied'));
  await expect(repairGbccUpstream(parameters, correlationId, clients)).rejects.toThrow('denied');
  expect(clients.audit).toHaveBeenCalledWith(expect.objectContaining({ status: 'FAILED_OR_RECONCILIATION_REQUIRED', correlationId }));
  expect(clients.patchDeployment).not.toHaveBeenCalled();
});

test('unknown patch outcome with no observed change is not retried or rolled back', async () => {
  const { parameters, clients } = fixture();
  clients.patchDeployment.mockRejectedValue(new Error('timeout'));
  await expect(repairGbccUpstream(parameters, correlationId, clients)).rejects.toThrow('CONCURRENT_CHANGE');
  expect(clients.patchDeployment).toHaveBeenCalledTimes(1);
});

test('unknown rollback outcome never reports restoration', async () => {
  const { parameters, clients } = fixture();
  const apply = clients.patchDeployment.getMockImplementation()!;
  clients.patchDeployment.mockImplementationOnce(apply).mockRejectedValueOnce(new Error('timeout'));
  clients.verifyMcpDashboard.mockRejectedValue(new Error('unavailable'));
  await expect(repairGbccUpstream(parameters, correlationId, clients)).rejects.toThrow('ROLLBACK_OUTCOME_UNKNOWN');
  expect(clients.audit).not.toHaveBeenCalledWith(expect.objectContaining({ status: 'CONFIGURATION_RESTORED_SERVICE_NOT_CERTIFIED' }));
});