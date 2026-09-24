import fs from 'node:fs';
import path from 'node:path';

import {
  MANAGED_DB_SECRET_SYNC_METADATA,
  MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
  dispatchManagedDbSecretSyncRunbook,
  validateManagedDbSecretSyncParameters,
} from './managedDbSecretSyncRunbook';
import type { KubectlRunner } from './managedDbSecretSyncRunbook';

const parameters = {
  operatorIdentity: 'KoreNet platform operator',
  reason: 'Restore empty managed PostgreSQL aliases from the canonical Key Vault record.',
  executionIntentObject: {
    runbookId: MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
    requestedAction: 'SYNC_KORENET_MANAGED_DB_SECRET',
    movesMoney: false,
    financialExecution: false,
    verificationOnly: false,
  },
};

function baseline(resourceVersion = '1') {
  const data: Record<string, string> = {
    preserved: Buffer.from('keep').toString('base64'),
  };
  return {
    apiVersion: 'v1',
    kind: 'Secret',
    metadata: {
      name: 'korenet-secrets',
      namespace: 'korenet',
      resourceVersion,
    },
    type: 'Opaque',
    data,
  };
}

describe('managed database secret sync runbook', () => {
  it('pins one Key Vault source, one Kubernetes Secret, and four aliases', () => {
    expect(MANAGED_DB_SECRET_SYNC_METADATA).toMatchObject({
      namespace: 'korenet',
      kubernetesSecret: 'korenet-secrets',
      keyVaultUrl: 'https://koreconfigsa.vault.azure.net',
      keyVaultSecret: 'FabricDb-ConnectionString',
      aliases: [
        'DATABASE_CONNECTION_STRING',
        'database-connection-string',
        'KORENET_PG_CONNECTION_STRING',
        'postgres-connection-string',
      ],
    });
  });

  it('rejects metadata overrides and financial intent', () => {
    expect(validateManagedDbSecretSyncParameters(
      MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
      { ...parameters, namespace: 'default' },
    )).toMatch(/unsupported parameters/);
    expect(validateManagedDbSecretSyncParameters(
      MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
      {
        ...parameters,
        executionIntentObject: { ...parameters.executionIntentObject, movesMoney: true },
      },
    )).toMatch(/prohibit financial execution/);
  });

  it('server-dry-runs without replacing the live Secret', async () => {
    const calls: Array<{ args: string[]; stdin?: string }> = [];
    const runner: KubectlRunner = async (args, stdin) => {
      calls.push({ args, stdin });
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(baseline()), stderr: '' };
      return { status: 0, stdout: 'secret/korenet-secrets replaced (server dry run)', stderr: '' };
    };
    const result = await dispatchManagedDbSecretSyncRunbook(
      '11111111-1111-4111-8111-111111111111',
      MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
      parameters,
      runner,
      async () => 'Host=managed;Password=secret',
    );
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({
      mode: 'DRY_RUN',
      secretValuesExposed: false,
      workloadsRestarted: false,
    });
    expect(calls.filter((call) => call.args.includes('replace'))).toHaveLength(1);
    expect(calls[1].args).toContain('--dry-run=server');
    expect(result.stdoutTail).not.toContain('Password=secret');
  });

  it('preserves unrelated keys and verifies all aliases after execute', async () => {
    let current = baseline();
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('--dry-run=server')) return { status: 0, stdout: 'dry-run', stderr: '' };
      current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
      current.metadata.resourceVersion = '2';
      return { status: 0, stdout: 'replaced', stderr: '' };
    };
    const result = await dispatchManagedDbSecretSyncRunbook(
      '22222222-2222-4222-8222-222222222222',
      MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      async () => 'Host=managed;Password=secret',
    );
    expect(result.status).toBe('COMPLETED');
    expect(current.data.preserved).toBe(Buffer.from('keep').toString('base64'));
    const expected = Buffer.from('Host=managed;Password=secret').toString('base64');
    for (const alias of MANAGED_DB_SECRET_SYNC_METADATA.aliases) {
      expect(current.data[alias]).toBe(expected);
    }
    expect(result.stdoutTail).not.toContain(expected);
    expect(result.stdoutTail).not.toContain('Password=secret');
  });

  it('restores the complete baseline when post-apply verification fails', async () => {
    const original = baseline();
    let current = baseline();
    let liveReplaceCount = 0;
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('--dry-run=server')) return { status: 0, stdout: 'dry-run', stderr: '' };
      liveReplaceCount += 1;
      current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
      current.metadata.resourceVersion = String(liveReplaceCount + 1);
      if (liveReplaceCount === 1) current.data['postgres-connection-string'] = '';
      return { status: 0, stdout: 'replaced', stderr: '' };
    };
    const result = await dispatchManagedDbSecretSyncRunbook(
      '33333333-3333-4333-8333-333333333333',
      MANAGED_DB_SECRET_SYNC_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      async () => 'Host=managed;Password=secret',
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('rollbackStatus=0');
    expect(liveReplaceCount).toBe(2);
    expect(current.data).toEqual(original.data);
  });

  it('is registered with exact least-privilege RBAC', () => {
    const root = path.resolve(__dirname, '../../..');
    const index = fs.readFileSync(
      path.join(root, 'Tools/runbook-executor/src/index.ts'),
      'utf8',
    );
    const deployment = fs.readFileSync(
      path.join(root, 'deploy/k8s/mcp-runbook-executor/deployment.yaml'),
      'utf8',
    );
    const dockerfile = fs.readFileSync(
      path.join(root, 'Tools/runbook-executor/Dockerfile'),
      'utf8',
    );
    const bootstrap = fs.readFileSync(
      path.join(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'),
      'utf8',
    );
    const rbac = fs.readFileSync(
      path.join(root, 'deploy/k8s/mcp-runbook-executor/rbac-managed-db-secret-sync.yaml'),
      'utf8',
    );
    const spec = fs.readFileSync(
      path.join(root, 'config/runbooks/RB-KORENET-MANAGED-DB-SECRET-SYNC-001.yaml'),
      'utf8',
    );
    expect(rbac).toContain('resourceNames: ["korenet-secrets"]');
    expect(rbac).toContain('verbs: ["get", "update"]');
    expect(rbac).not.toMatch(/list|create|delete|patch/);
    expect(spec).toContain('workloadsRestarted: false');
    expect(spec).toContain('no secret values in logs');
    expect(index).toContain('runbookId: MANAGED_DB_SECRET_SYNC_RUNBOOK_ID');
    expect(index).toContain('dispatchManagedDbSecretSyncRunbook');
    expect(index).toContain('validateManagedDbSecretSyncParameters(runbookId, parameters)');
    expect(index.indexOf('validateManagedDbSecretSyncParameters(runbookId, parameters)'))
      .toBeLessThan(index.indexOf('approvalDecision = await verifyApprovalEnvelope('));
    const dispatchStart = index.indexOf(
      '} else if (runbookId === MANAGED_DB_SECRET_SYNC_RUNBOOK_ID)',
    );
    expect(dispatchStart).toBeGreaterThan(0);
    expect(index.slice(dispatchStart, dispatchStart + 1800)).toContain(
      "publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'",
    );
    expect(deployment).toMatch(
      /- name: RUNBOOK_DISABLE_MANAGED_DB_SECRET_SYNC\r?\n\s+value: "false"/,
    );
    expect(dockerfile).toContain('RB-KORENET-MANAGED-DB-SECRET-SYNC-001.yaml');
    expect(bootstrap).toContain('rbac-managed-db-secret-sync.yaml');
    expect(bootstrap).toContain('update secret/korenet-secrets');
    expect(bootstrap).toContain('delete secret/korenet-secrets');
  });
});
