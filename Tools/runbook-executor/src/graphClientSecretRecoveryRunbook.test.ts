import fs from 'node:fs';
import path from 'node:path';

import {
  GRAPH_CLIENT_SECRET_RECOVERY_METADATA,
  GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
  dispatchGraphClientSecretRecoveryRunbook,
  validateGraphClientSecretRecoveryParameters,
} from './graphClientSecretRecoveryRunbook';
import type { KubectlRunner } from './graphClientSecretRecoveryRunbook';

const parameters = {
  operatorIdentity: 'KoreNet platform operator',
  reason: 'Restore the empty Microsoft Graph client secret alias and recover its consumers.',
  executionIntentObject: {
    runbookId: GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
    requestedAction: 'RECOVER_KORENET_GRAPH_CLIENT_SECRET',
    movesMoney: false,
    financialExecution: false,
    verificationOnly: false,
  },
};

function baseline(resourceVersion = '1') {
  return {
    apiVersion: 'v1',
    kind: 'Secret',
    metadata: {
      name: 'korenet-secrets',
      namespace: 'korenet',
      resourceVersion,
    },
    type: 'Opaque',
    data: {
      'azure-client-secret': '',
      preserved: Buffer.from('keep').toString('base64'),
    } as Record<string, string>,
  };
}

describe('Microsoft Graph client secret recovery runbook', () => {
  it('pins the source, target, key, and consumers', () => {
    expect(GRAPH_CLIENT_SECRET_RECOVERY_METADATA).toMatchObject({
      namespace: 'korenet',
      kubernetesSecret: 'korenet-secrets',
      kubernetesKey: 'azure-client-secret',
      keyVaultUrl: 'https://koreconfigsa.vault.azure.net',
      keyVaultSecret: 'client-secret',
      deployments: ['kma', 'settlements-dashboard'],
    });
  });

  it('rejects scope overrides and financial intent', () => {
    expect(validateGraphClientSecretRecoveryParameters(
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, namespace: 'default' },
    )).toMatch(/unsupported parameters/);
    expect(validateGraphClientSecretRecoveryParameters(
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      {
        ...parameters,
        executionIntentObject: { ...parameters.executionIntentObject, movesMoney: true },
      },
    )).toMatch(/prohibit financial execution/);
  });

  it('server-dry-runs without replacing or restarting', async () => {
    const calls: Array<{ args: string[]; stdin?: string }> = [];
    const runner: KubectlRunner = async (args, stdin) => {
      calls.push({ args, stdin });
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(baseline()), stderr: '' };
      return { status: 0, stdout: 'dry-run', stderr: '' };
    };
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '11111111-1111-4111-8111-111111111111',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      parameters,
      runner,
      async () => 'graph-secret-value',
    );
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({
      mode: 'DRY_RUN',
      sourceNonEmpty: true,
      secretValuesExposed: false,
      workloadsRestarted: false,
    });
    expect(calls.filter((call) => call.args.includes('replace'))).toHaveLength(1);
    expect(calls.some((call) => call.args.includes('restart'))).toBe(false);
    expect(result.stdoutTail).not.toContain('graph-secret-value');
    expect(result.stdoutTail).not.toContain(Buffer.from('graph-secret-value').toString('base64'));
  });

  it('preserves unrelated keys, verifies the alias, and restarts only fixed consumers', async () => {
    let current = baseline();
    const calls: string[][] = [];
    const runner: KubectlRunner = async (args, stdin) => {
      calls.push(args);
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('--dry-run=server')) return { status: 0, stdout: 'dry-run', stderr: '' };
      if (args.includes('replace')) {
        current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
        current.metadata.resourceVersion = '2';
      }
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '22222222-2222-4222-8222-222222222222',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      async () => 'graph-secret-value',
    );
    expect(result.status).toBe('COMPLETED');
    expect(current.data.preserved).toBe(Buffer.from('keep').toString('base64'));
    expect(current.data['azure-client-secret']).toBe(Buffer.from('graph-secret-value').toString('base64'));
    expect(calls.filter((args) => args.includes('restart')).map((args) => args[4])).toEqual([
      'deployment/kma',
      'deployment/settlements-dashboard',
    ]);
    expect(result.stdoutTail).not.toContain('graph-secret-value');
  });

  it('restores the complete baseline when secret verification fails', async () => {
    const original = baseline();
    let current = baseline();
    let liveReplaceCount = 0;
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('--dry-run=server')) return { status: 0, stdout: 'dry-run', stderr: '' };
      liveReplaceCount += 1;
      current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
      current.metadata.resourceVersion = String(liveReplaceCount + 1);
      if (liveReplaceCount === 1) current.data.preserved = '';
      return { status: 0, stdout: 'replaced', stderr: '' };
    };
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '33333333-3333-4333-8333-333333333333',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      async () => 'graph-secret-value',
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('rollbackStatus=0');
    expect(liveReplaceCount).toBe(2);
    expect(current.data).toEqual(original.data);
  });

  it('retains the verified canonical secret when a consumer rollout fails', async () => {
    let current = baseline();
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('--dry-run=server')) return { status: 0, stdout: 'dry-run', stderr: '' };
      if (args.includes('replace')) {
        current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
        current.metadata.resourceVersion = '2';
        return { status: 0, stdout: 'replaced', stderr: '' };
      }
      if (args.includes('status')) return { status: 1, stdout: '', stderr: 'timed out' };
      return { status: 0, stdout: 'restarted', stderr: '' };
    };
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '44444444-4444-4444-8444-444444444444',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      async () => 'graph-secret-value',
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('verified secret retained');
    expect(current.data['azure-client-secret']).toBe(Buffer.from('graph-secret-value').toString('base64'));
  });

  it('is registered, packaged, enabled, and bound to exact RBAC', () => {
    const root = path.resolve(__dirname, '../../..');
    const index = fs.readFileSync(path.join(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
    const deployment = fs.readFileSync(
      path.join(root, 'deploy/k8s/mcp-runbook-executor/deployment.yaml'),
      'utf8',
    );
    const dockerfile = fs.readFileSync(path.join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const bootstrap = fs.readFileSync(
      path.join(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'),
      'utf8',
    );
    const rbac = fs.readFileSync(
      path.join(root, 'deploy/k8s/mcp-runbook-executor/rbac-graph-client-secret-recovery.yaml'),
      'utf8',
    );
    const spec = fs.readFileSync(
      path.join(root, 'config/runbooks/RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.yaml'),
      'utf8',
    );
    expect(rbac).toContain('resourceNames: ["korenet-secrets"]');
    expect(rbac).toContain('verbs: ["get", "update"]');
    expect(rbac).toContain('resourceNames: ["kma", "settlements-dashboard"]');
    expect(rbac).toContain('verbs: ["get", "patch", "watch"]');
    expect(rbac).not.toMatch(/list|create|delete/);
    expect(spec).toContain('sourceSecret: client-secret');
    expect(spec).toContain('kubernetesKey: azure-client-secret');
    expect(index).toContain('runbookId: GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID');
    expect(index).toContain('dispatchGraphClientSecretRecoveryRunbook');
    expect(index).toContain('validateGraphClientSecretRecoveryParameters(runbookId, parameters)');
    expect(index.indexOf('validateGraphClientSecretRecoveryParameters(runbookId, parameters)'))
      .toBeLessThan(index.indexOf('approvalDecision = await verifyApprovalEnvelope('));
    expect(deployment).toMatch(
      /- name: RUNBOOK_DISABLE_GRAPH_CLIENT_SECRET_RECOVERY\r?\n\s+value: "false"/,
    );
    expect(dockerfile).toContain('RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.yaml');
    expect(bootstrap).toContain('rbac-graph-client-secret-recovery.yaml');
    expect(bootstrap).toContain('patch deployments.apps/kma');
    expect(bootstrap).toContain('patch deployments.apps/settlements-dashboard');
  });
});