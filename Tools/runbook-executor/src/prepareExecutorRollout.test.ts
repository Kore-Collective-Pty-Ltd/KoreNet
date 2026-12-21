import { prepareExecutorRollout } from './prepareExecutorRollout';
import { hashApprovalParameters } from './approvalEnvelope';

const baseline = `korenetsacr.azurecr.io/mcp-runbook-executor@sha256:${'a'.repeat(64)}`;
const candidate = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'b'.repeat(64)}`;
const now = new Date('2026-10-16T00:00:00Z');

function input() {
  const scope = { baselineImage: baseline, candidateImage: candidate };
  const record = <Extra extends object>(extra: Extra) => ({
    status: 'PASS', receiptId: 'fixture-receipt', sourceRef: 'fixture-source',
    observedAtUtc: '2026-10-15T23:59:00Z', scope, ...extra,
  });
  return {
    baselineImage: baseline, candidateImage: candidate,
    deployment: {
      metadata: { namespace: 'korenet-copilot', name: 'mcp-runbook-executor', uid: 'deployment', generation: 3 },
      spec: { replicas: 1, template: { spec: { containers: [{ name: 'mcp-runbook-executor', image: baseline }] } } },
      status: { observedGeneration: 3, readyReplicas: 1, availableReplicas: 1, updatedReplicas: 1 },
    },
    replicaSets: [{ metadata: { uid: 'rs', ownerReferences: [{ kind: 'Deployment', controller: true, uid: 'deployment' }] } }],
    pods: [{
      metadata: { uid: 'pod', ownerReferences: [{ kind: 'ReplicaSet', controller: true, uid: 'rs' }] },
      spec: { containers: [{ name: 'mcp-runbook-executor', image: baseline }] },
      status: { conditions: [{ type: 'Ready', status: 'True' }],
        containerStatuses: [{ name: 'mcp-runbook-executor', ready: true, imageID: baseline }] },
    }],
    endpointSlices: [{ metadata: { namespace: 'korenet-copilot', labels: { 'kubernetes.io/service-name': 'mcp-runbook-executor' } },
      endpoints: [{ conditions: { ready: true }, targetRef: { kind: 'Pod', uid: 'pod' } }] }],
    evidence: {
      artifact: record({ registryDigestVerified: true, sourceUnionVerified: true, sqlOnlyRuntimeVerified: true }),
      sqlTarget: record({
        server: 'korenet-sql-san-prod.database.windows.net', database: 'KoreNetProd',
        principalRef: 'fixture-identity', runtimeBindingVerified: true, schemaVerified: true,
        requiredPermissionsVerified: true,
      }),
      history: record({
        sourceRows: 7, targetRows: 7, sourceSha256: 'c'.repeat(64), targetSha256: 'c'.repeat(64),
        unresolvedExecutions: 0, noOtherWritersVerified: true,
      }),
      nonce: record({ previousStoreRef: 'same-store', targetStoreRef: 'same-store', continuityVerified: true }),
      platform: record({ pnrState: 'Armed', killSwitchArmed: false, executorReachable: true }),
    },
  };
}

describe('non-executing rollout preparation', () => {
  it('prepares exact-bound parameters only when all recorded prerequisites pass', () => {
    const report = prepareExecutorRollout(input(), now);
    expect(report.status).toBe('PREPARED_FOR_OPERATOR_REVIEW');
    expect(report.parametersSha256).toBe(hashApprovalParameters(report.parameters as Record<string, unknown>));
    expect(report.signed).toBe(false);
    expect(report.submitted).toBe(false);
    expect(report.executed).toBe(false);
    expect(report.revalidationRequiredAtExecution).toBe(true);
  });

  it('does not invent missing SQL, migration or authority evidence', () => {
    const report = prepareExecutorRollout({ ...input(), evidence: {} }, now);
    expect(report.status).toBe('BLOCKED_NOT_SIGNABLE');
    expect(report.blockers).toEqual(expect.arrayContaining([
      'SQLTARGET_EVIDENCE_MISSING_OR_STALE', 'HISTORY_EVIDENCE_MISSING_OR_STALE',
      'NONCE_EVIDENCE_MISSING_OR_STALE',
    ]));
  });

  it('rejects changed images and unowned rollback pods', () => {
    const value = input();
    value.deployment.spec.template.spec.containers[0].image = candidate;
    value.pods[0].metadata.ownerReferences[0].uid = 'other-rs';
    const report = prepareExecutorRollout(value, now);
    expect(report.blockers).toEqual(expect.arrayContaining(['EXECUTOR_BASELINE_NOT_CONVERGED', 'ROLLBACK_PODS_NOT_ATTESTED']));
  });

  it('requires independently correlated Ready service endpoints', () => {
    const value = input();
    value.endpointSlices[0].endpoints[0].targetRef.uid = 'other-pod';
    expect(prepareExecutorRollout(value, now).blockers).toContain('SERVICE_ENDPOINTS_NOT_READY');
  });

  it('blocks count/hash drift, unresolved executions and a changed nonce store', () => {
    const value = input();
    value.evidence.history.targetRows = 6;
    value.evidence.history.unresolvedExecutions = 1;
    value.evidence.nonce.targetStoreRef = 'new-empty-store';
    expect(prepareExecutorRollout(value, now).blockers).toEqual(expect.arrayContaining([
      'PERSISTENCE_HISTORY_NOT_RECONCILED', 'APPROVAL_REPLAY_CONTINUITY_NOT_VERIFIED',
    ]));
  });

  it('blocks stale evidence and the kill-switch', () => {
    const value = input();
    value.evidence.sqlTarget.observedAtUtc = '2026-10-15T12:00:00Z';
    value.evidence.platform.killSwitchArmed = true;
    expect(prepareExecutorRollout(value, now).blockers).toEqual(expect.arrayContaining([
      'SQLTARGET_EVIDENCE_MISSING_OR_STALE', 'PLATFORM_NOT_READY',
    ]));
  });

  it('rejects mutable or wrong-repository candidate artifacts', () => {
    expect(() => prepareExecutorRollout({ ...input(), candidateImage: baseline }, now)).toThrow();
    expect(() => prepareExecutorRollout({ ...input(), candidateImage: 'korenetsacr.azurecr.io/mcp/runbook-executor:latest' }, now)).toThrow();
  });
});
