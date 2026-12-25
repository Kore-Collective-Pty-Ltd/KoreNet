import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  attestPhaseZeroExecutorBringup,
  PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID,
} from './phaseZeroExecutorBringupRunbook';

const image = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`;
const parameters = {
  image,
  sourceSha: '5fed5410547d54e95acae6ce2b152c2df6f2ccef',
  buildWorkflowRunId: '31288835081',
  rolloutWorkflowRunId: '31289205493',
  attestExistingDeployment: true,
  executionIntentObject: {
    runbookId: PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID,
    requestedAction: 'ATTEST_EXISTING_PHASE0_EXECUTOR',
    verificationOnly: true,
    movesMoney: false,
  },
};
const snapshot = {
  metadata: { name: 'mcp-runbook-executor', namespace: 'korenet-copilot', generation: 250 },
  spec: {
    replicas: 2,
    template: { spec: { containers: [{ name: 'mcp-runbook-executor', image }] } },
  },
  status: {
    observedGeneration: 250,
    updatedReplicas: 2,
    readyReplicas: 2,
    availableReplicas: 2,
  },
};

describe(PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID, () => {
  it('attests the fixed existing deployment without mutation', () => {
    const result = attestPhaseZeroExecutorBringup({
      parameters,
      correlationId: 'a3814ca4-ebf8-4f18-a441-dd51d185bed2',
      deploymentSnapshot: snapshot,
    });

    expect(result.executionStatus).toBe('ATTESTED_EXISTING_DEPLOYMENT');
    expect(result.deployment.image).toBe(image);
    expect(result.deployment.readyReplicas).toBe(2);
    expect(result.deploymentChanged).toBe(false);
    expect(result.paymentOrSettlementTriggered).toBe(false);
    expect(result.movementExecuted).toBe(false);
  });

  it('rejects a different deployed digest', () => {
    expect(() => attestPhaseZeroExecutorBringup({
      parameters,
      correlationId: 'a3814ca4-ebf8-4f18-a441-dd51d185bed2',
      deploymentSnapshot: {
        ...snapshot,
        spec: {
          ...snapshot.spec,
          template: { spec: { containers: [{ name: 'mcp-runbook-executor', image: image.replace(/a+$/, 'b'.repeat(64)) }] } },
        },
      },
    })).toThrow(/image does not match/);
  });

  it('rejects an incomplete rollout', () => {
    expect(() => attestPhaseZeroExecutorBringup({
      parameters,
      correlationId: 'a3814ca4-ebf8-4f18-a441-dd51d185bed2',
      deploymentSnapshot: {
        ...snapshot,
        status: { ...snapshot.status, readyReplicas: 1 },
      },
    })).toThrow(/not fully rolled out/);
  });

  it('rejects any target override or mutation intent', () => {
    expect(() => attestPhaseZeroExecutorBringup({
      parameters: { ...parameters, namespace: 'other' },
      correlationId: 'a3814ca4-ebf8-4f18-a441-dd51d185bed2',
      deploymentSnapshot: snapshot,
    })).toThrow(/Unsupported Phase-0 attestation parameters/);
    expect(() => attestPhaseZeroExecutorBringup({
      parameters: { ...parameters, attestExistingDeployment: false },
      correlationId: 'a3814ca4-ebf8-4f18-a441-dd51d185bed2',
      deploymentSnapshot: snapshot,
    })).toThrow('attestExistingDeployment must be true');
  });

  it('is registered, dispatchable, freeze-allowed, and source documented', () => {
    const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
    const freeze = readFileSync(join(__dirname, 'changeFreeze.ts'), 'utf8');
    const spec = readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'runbooks', 'rb-phase0-executor-bringup-001.yaml'),
      'utf8'
    );
    expect(source).toContain('runbookId: PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID');
    expect(source).toContain('result = attestPhaseZeroExecutorBringup({');
    expect(freeze).toContain(PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID);
    expect(spec).toContain('status: ACTIVE_EXISTING_DEPLOYMENT_ATTESTATION');
    expect(spec).toContain('deploymentChanged: false');
  });
});
