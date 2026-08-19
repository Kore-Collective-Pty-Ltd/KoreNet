import fs from 'node:fs';
import path from 'node:path';
import {
  INVESTEC_PB_ACTIVATION_METADATA,
  INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
  dispatchInvestecPbSecretProvisionRunbook,
  validateInvestecPbSecretProvisionParameters,
} from './investecPbSecretProvisionRunbook';
import type { InvestecPbProcessRunner } from './investecPbSecretProvisionRunbook';

const validParameters = {
  operatorIdentity: 'Investec platform operator',
  reason: 'Activate the approved dormant Investec credential projection.',
  executionIntentObject: {
    runbookId: INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
    requestedAction: 'ACTIVATE_INVESTEC_PB_SECRET_PROJECTION',
    movesMoney: false,
    financialExecution: false,
    quorumRequired: true,
  },
};

describe('Investec PB secret projection runbook', () => {
  it('pins the metadata derived from the dormant deployment and SPC', () => {
    expect(INVESTEC_PB_ACTIVATION_METADATA).toMatchObject({
      namespace: 'default',
      deployment: 'investec-pb',
      secretProviderClass: 'investec-pb-spc',
      kubernetesSecret: 'investec-pb-secrets',
      keyVaultName: 'koreconfigsa',
      tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
      userAssignedIdentityClientId: '71ab2b92-a0c1-4c66-a3c7-868df99a822b',
      csiDriver: 'secrets-store.csi.k8s.io',
      keyVaultObjects: [
        'investec-client-id',
        'investec-client-secret',
        'investec-api-key',
      ],
    });
  });

  it('rejects metadata overrides and an intent that omits the external quorum requirement', () => {
    expect(validateInvestecPbSecretProvisionParameters(
      INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
      { ...validParameters, keyVaultName: 'other-vault' },
    )).toMatch(/cannot override fixed activation metadata/);
    expect(validateInvestecPbSecretProvisionParameters(
      INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
      {
        ...validParameters,
        executionIntentObject: {
          ...validParameters.executionIntentObject,
          quorumRequired: false,
        },
      },
    )).toMatch(/quorumRequired must be true/);
  });

  it('routes dry-run through the full Python preflight without mutating in the test', async () => {
    const runner: InvestecPbProcessRunner = jest.fn(async () => ({
      status: 'COMPLETED' as const,
      exitCode: 0,
      stdoutTail: JSON.stringify({
        status: 'DRY_RUN',
        quorumRequired: true,
        secretValuesRead: false,
        rollbackOnFailure: true,
      }),
      stderrTail: '',
    }));
    const result = await dispatchInvestecPbSecretProvisionRunbook(
      '11111111-1111-4111-8111-111111111111',
      `CONFIRM RUNBOOK EXECUTION: ${INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID}`,
      INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID,
      validParameters,
      runner,
    );
    expect(result).toMatchObject({ status: 'COMPLETED', exitCode: 0, stderrTail: '' });
    expect(JSON.parse(result.stdoutTail)).toMatchObject({
      status: 'DRY_RUN',
      quorumRequired: true,
      secretValuesRead: false,
      rollbackOnFailure: true,
    });
    expect(runner).toHaveBeenCalledWith(
      'python3',
      [expect.stringContaining('rb_investec_pb_secret_provision_001.py')],
      expect.objectContaining({
        timeoutMs: 900_000,
        env: expect.objectContaining({
          KORENET_RUNBOOK_PARAMETERS: expect.not.stringContaining('"execute":true'),
          KORENET_QUORUM_REQUEST_PATH: expect.stringContaining(
            'QUORUM_REQUEST_RB-INVESTEC-PB-SECRET-PROVISION-001.json',
          ),
        }),
      }),
    );
  });

  it('is registered, packaged and bound to exact least-privilege RBAC', () => {
    const root = path.resolve(__dirname, '../../..');
    const index = fs.readFileSync(path.join(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
    const dockerfile = fs.readFileSync(path.join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const ci = fs.readFileSync(
      path.join(root, '.github/workflows/runbook-executor-ci.yml'),
      'utf8',
    );
    const deployment = fs.readFileSync(
      path.join(root, 'deploy/k8s/mcp-runbook-executor/deployment.yaml'),
      'utf8',
    );
    const rbac = fs.readFileSync(
      path.join(root, 'deploy/k8s/mcp-runbook-executor/investec-pb-secret-provision-rbac.yaml'),
      'utf8',
    );
    const spec = fs.readFileSync(
      path.join(root, 'config/runbooks/RB-INVESTEC-PB-SECRET-PROVISION-001.yaml'),
      'utf8',
    );
    expect(index).toContain('runbookId: INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID');
    expect(index).not.toContain('quorumApprovalEnvelope');
    expect(index).toContain('validateInvestecPbSecretProvisionParameters(runbookId, parameters)');
    expect(index.indexOf('validateInvestecPbSecretProvisionParameters(runbookId, parameters)'))
      .toBeLessThan(index.indexOf('approvalDecision = await verifyApprovalEnvelope('));
    expect(index).toContain('dispatchInvestecPbSecretProvisionRunbook');
    const dispatchStart = index.indexOf(
      '} else if (runbookId === INVESTEC_PB_SECRET_PROVISION_RUNBOOK_ID)',
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = index.slice(dispatchStart, dispatchStart + 1800);
    expect(dispatch).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dockerfile).toContain('Scripts/rb_investec_pb_secret_provision_001.py');
    expect(dockerfile).toContain('RB-INVESTEC-PB-SECRET-PROVISION-001.yaml');
    expect(dockerfile).toContain(
      'QUORUM_REQUEST_RB-INVESTEC-PB-SECRET-PROVISION-001.json',
    );
    expect(ci).toContain('python -m pytest tests/test_rb_investec_pb_secret_provision_001.py -q');
    expect(deployment).toMatch(
      /- name: RUNBOOK_DISABLE_INVESTEC_PB_SECRET_PROVISION\r?\n\s+value: "false"/,
    );
    expect(spec).toContain('status: QUORUM_REACHED_PENDING_DEPLOYMENT');
    expect(spec).toContain('quorumRequired: true');
    expect(spec).toContain('rollbackOnFailure: true');
    expect(rbac).toContain('resourceNames: ["investec-pb"]');
    expect(rbac).toContain('resourceNames: ["investec-pb-spc"]');
    expect(rbac).toContain('resourceNames: ["secrets-store.csi.k8s.io"]');
    expect(rbac).not.toContain('resources: ["secrets"]');
    expect(rbac).not.toContain('"delete"');
    expect(rbac).not.toContain('verbs: ["list"]');
    expect(rbac).not.toContain('verbs: ["create"]');
  });
});