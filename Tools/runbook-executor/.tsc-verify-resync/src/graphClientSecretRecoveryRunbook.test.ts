import fs from 'node:fs';
import path from 'node:path';

import {
  GRAPH_CLIENT_SECRET_RECOVERY_METADATA,
  GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
  dispatchGraphClientSecretRecoveryRunbook,
  validateGraphClientSecretRecoveryParameters,
} from './graphClientSecretRecoveryRunbook';
import type {
  GraphCredentialPort,
  KeyVaultPort,
  KubectlRunner,
} from './graphClientSecretRecoveryRunbook';

const parameters = {
  operatorIdentity: 'KoreNet platform operator',
  reason: 'Rotate and restore the invalid Microsoft Graph client credential.',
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
      MicrosoftGraph__TenantId: Buffer.from(GRAPH_CLIENT_SECRET_RECOVERY_METADATA.tenantId).toString('base64'),
      MicrosoftGraph__ClientId: Buffer.from(
        GRAPH_CLIENT_SECRET_RECOVERY_METADATA.applicationClientId,
      ).toString('base64'),
      MicrosoftGraph__ClientSecret: Buffer.from('invalid-secret').toString('base64'),
      preserved: Buffer.from('keep').toString('base64'),
    } as Record<string, string>,
  };
}

function ports(storedValue?: string) {
  const graphCalls = {
    create: 0,
    remove: [] as string[],
    validate: [] as string[],
    recoveryCredentials: [] as string[],
  };
  const vaultWrites: string[] = [];
  const graph: GraphCredentialPort = {
    validate: async (value) => {
      graphCalls.validate.push(value);
      return value === 'valid-secret';
    },
    listRecoveryCredentials: async () => graphCalls.recoveryCredentials,
    create: async () => {
      graphCalls.create += 1;
      return { keyId: 'new-key-id', secretText: 'valid-secret', expiresAt: '2027-09-01T00:00:00Z' };
    },
    remove: async (keyId) => { graphCalls.remove.push(keyId); },
  };
  const keyVault: KeyVaultPort = {
    read: async () => storedValue === undefined ? undefined : { value: storedValue, version: 'existing-version' },
    write: async (value) => {
      vaultWrites.push(value);
      return { version: 'new-version' };
    },
  };
  return { graph, graphCalls, keyVault, vaultWrites };
}

describe('Microsoft Graph client secret recovery runbook', () => {
  it('pins the Entra application, target alias, vault secret, and SA consumer', () => {
    expect(GRAPH_CLIENT_SECRET_RECOVERY_METADATA).toMatchObject({
      tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
      applicationClientId: '806affba-91cf-427b-b5bd-2442e24b4961',
      applicationObjectId: '96d81e5d-0a57-4d1a-8c57-5e52ae092b04',
      kubernetesKey: 'MicrosoftGraph__ClientSecret',
      keyVaultSecret: 'microsoft-graph-client-secret',
      deployment: 'korenet-akskoreneet-sa-payment-visibility',
    });
  });

  it('rejects scope overrides and financial intent', () => {
    expect(validateGraphClientSecretRecoveryParameters(
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, applicationClientId: 'override' },
    )).toMatch(/unsupported parameters/);
    expect(validateGraphClientSecretRecoveryParameters(
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      {
        ...parameters,
        executionIntentObject: { ...parameters.executionIntentObject, movesMoney: true },
      },
    )).toMatch(/prohibit financial execution/);
  });

  it('dry-runs Kubernetes without creating or persisting a credential', async () => {
    const calls: string[][] = [];
    const runner: KubectlRunner = async (args) => {
      calls.push(args);
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(baseline()), stderr: '' };
      return { status: 0, stdout: 'dry-run', stderr: '' };
    };
    const testPorts = ports('invalid-secret');
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '11111111-1111-4111-8111-111111111111',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      parameters,
      runner,
      testPorts.graph,
      testPorts.keyVault,
    );
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({
      mode: 'DRY_RUN',
      rotationRequired: true,
      secretValuesExposed: false,
      workloadsRestarted: false,
    });
    expect(testPorts.graphCalls.create).toBe(0);
    expect(testPorts.vaultWrites).toHaveLength(0);
    expect(calls.filter((args) => args.includes('replace'))).toHaveLength(1);
  });

  it('rotates an invalid credential, preserves unrelated keys, and restarts only SA', async () => {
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
    const testPorts = ports('invalid-secret');
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '22222222-2222-4222-8222-222222222222',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
    );
    expect(result.status).toBe('COMPLETED');
    expect(testPorts.graphCalls.create).toBe(1);
    expect(testPorts.vaultWrites).toEqual(['valid-secret']);
    expect(current.data.preserved).toBe(Buffer.from('keep').toString('base64'));
    expect(current.data.MicrosoftGraph__ClientSecret).toBe(Buffer.from('valid-secret').toString('base64'));
    expect(calls.filter((args) => args.includes('restart')).map((args) => args[4])).toEqual([
      'deployment/korenet-akskoreneet-sa-payment-visibility',
    ]);
    expect(result.stdoutTail).not.toContain('valid-secret');
    expect(result.stdoutTail).not.toContain(Buffer.from('valid-secret').toString('base64'));
  });

  it('reuses a valid vault credential without creating another one', async () => {
    let current = baseline();
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('replace') && !args.includes('--dry-run=server')) {
        current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
        current.metadata.resourceVersion = '2';
      }
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const testPorts = ports('valid-secret');
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '33333333-3333-4333-8333-333333333333',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
    );
    expect(result.status).toBe('COMPLETED');
    expect(testPorts.graphCalls.create).toBe(0);
    expect(testPorts.vaultWrites).toHaveLength(0);
  });

  it('retains a created credential in Key Vault when it has not yet propagated', async () => {
    const runner: KubectlRunner = async (args) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(baseline()), stderr: '' };
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const testPorts = ports('invalid-secret');
    testPorts.graph.validate = async () => false;
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '44444444-4444-4444-8444-444444444444',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
      async () => undefined,
    );
    expect(result.status).toBe('FAILED');
    // The secret text is only returned by addPassword once, so discarding it would
    // strand the credential; the next run re-reads and re-validates it instead.
    expect(testPorts.vaultWrites).toEqual(['valid-secret']);
    expect(testPorts.graphCalls.remove).toEqual([]);
    expect(JSON.parse(result.stderrTail)).toMatchObject({
      stage: 'new-credential-validation',
      cleanup: 'credential retained in Key Vault for idempotent retry',
    });
  });

  it('removes a created credential when it cannot be persisted at all', async () => {
    const runner: KubectlRunner = async (args) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(baseline()), stderr: '' };
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const testPorts = ports('invalid-secret');
    testPorts.keyVault.write = async () => { throw new Error('key vault unavailable'); };
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '99999999-9999-4999-8999-999999999999',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
      async () => undefined,
    );
    expect(result.status).toBe('FAILED');
    expect(testPorts.graphCalls.remove).toEqual(['new-key-id']);
    expect(JSON.parse(result.stderrTail)).toMatchObject({
      stage: 'key-vault-write',
      cleanup: 'unpersisted Entra credential removed',
    });
  });

  it('reconciles prior recovery credentials before creating a replacement', async () => {
    let current = baseline();
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('replace') && !args.includes('--dry-run=server')) {
        current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
        current.metadata.resourceVersion = '2';
      }
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const testPorts = ports('invalid-secret');
    testPorts.graphCalls.recoveryCredentials.push('orphan-one', 'orphan-two');
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '55555555-5555-4555-8555-555555555555',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
      async () => undefined,
    );
    expect(result.status).toBe('COMPLETED');
    expect(testPorts.graphCalls.remove).toEqual(['orphan-one', 'orphan-two']);
    expect(JSON.parse(result.stdoutTail).orphanCredentialsRemoved).toBe(2);
  });

  it('retries validation while a newly-created credential propagates', async () => {
    let current = baseline();
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('replace') && !args.includes('--dry-run=server')) {
        current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
        current.metadata.resourceVersion = '2';
      }
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const testPorts = ports('invalid-secret');
    let attempts = 0;
    testPorts.graph.validate = async (value) => value === 'valid-secret' && ++attempts === 3;
    const delays: number[] = [];
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '66666666-6666-4666-8666-666666666666',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
      async (milliseconds) => { delays.push(milliseconds); },
    );
    expect(result.status).toBe('COMPLETED');
    expect(attempts).toBe(3);
    expect(delays).toEqual([5_000, 5_000]);
  });

  it('retries Entra credential writes that lose the application concurrency check', async () => {
    let current = baseline();
    const runner: KubectlRunner = async (args, stdin) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(current), stderr: '' };
      if (args.includes('replace') && !args.includes('--dry-run=server')) {
        current = JSON.parse(stdin ?? '{}') as ReturnType<typeof baseline>;
        current.metadata.resourceVersion = '2';
      }
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const testPorts = ports('invalid-secret');
    testPorts.graphCalls.recoveryCredentials.push('orphan-key-id');

    // Removing the orphan bumps the application version, so the first removal and
    // the immediately following addPassword both lose the optimistic check once.
    let removeAttempts = 0;
    testPorts.graph.remove = async (keyId) => {
      if (++removeAttempts === 1) {
        throw new Error('Microsoft Graph removePassword failed with HTTP 409; code=Directory_ConcurrencyViolation');
      }
      testPorts.graphCalls.remove.push(keyId);
    };
    let createAttempts = 0;
    testPorts.graph.create = async () => {
      if (++createAttempts === 1) {
        throw new Error('Microsoft Graph addPassword failed with HTTP 409; code=Directory_ConcurrencyViolation');
      }
      testPorts.graphCalls.create += 1;
      return { keyId: 'new-key-id', secretText: 'valid-secret', expiresAt: '2027-09-01T00:00:00Z' };
    };

    const delays: number[] = [];
    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '77777777-7777-4777-8777-777777777777',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
      async (milliseconds) => { delays.push(milliseconds); },
    );

    expect(result.status).toBe('COMPLETED');
    expect(removeAttempts).toBe(2);
    expect(createAttempts).toBe(2);
    expect(testPorts.graphCalls.remove).toEqual(['orphan-key-id']);
    expect(testPorts.graphCalls.create).toBe(1);
    expect(testPorts.vaultWrites).toEqual(['valid-secret']);
    // One backoff per retried write, ahead of the validation polling delays.
    expect(delays.filter((ms) => ms === 2_000)).toHaveLength(2);
  });

  it('surfaces the failing stage when concurrency retries are exhausted', async () => {
    const runner: KubectlRunner = async (args) => {
      if (args.includes('get')) return { status: 0, stdout: JSON.stringify(baseline()), stderr: '' };
      return { status: 0, stdout: 'ok', stderr: '' };
    };
    const testPorts = ports('invalid-secret');
    let createAttempts = 0;
    testPorts.graph.create = async () => {
      createAttempts += 1;
      throw new Error('Microsoft Graph addPassword failed with HTTP 409; code=Directory_ConcurrencyViolation');
    };

    const result = await dispatchGraphClientSecretRecoveryRunbook(
      '88888888-8888-4888-8888-888888888888',
      GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID,
      { ...parameters, execute: true },
      runner,
      testPorts.graph,
      testPorts.keyVault,
      async () => { /* no real backoff under test */ },
    );

    expect(result.status).toBe('FAILED');
    expect(createAttempts).toBe(5);
    expect(JSON.parse(result.stderrTail)).toMatchObject({
      stage: 'entra-add-password',
      error: expect.stringContaining('Directory_ConcurrencyViolation'),
    });
    expect(testPorts.vaultWrites).toHaveLength(0);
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
    expect(rbac).toContain('resourceNames: ["korenet-akskoreneet-sa-payment-visibility"]');
    expect(rbac).not.toMatch(/list|create|delete/);
    expect(spec).toContain('sourceSecret: microsoft-graph-client-secret');
    expect(spec).toContain('kubernetesKey: MicrosoftGraph__ClientSecret');
    expect(index).toContain('runbookId: GRAPH_CLIENT_SECRET_RECOVERY_RUNBOOK_ID');
    expect(index).toContain('dispatchGraphClientSecretRecoveryRunbook');
    expect(deployment).toMatch(
      /- name: RUNBOOK_DISABLE_GRAPH_CLIENT_SECRET_RECOVERY\r?\n\s+value: "false"/,
    );
    expect(dockerfile).toContain('RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.yaml');
    expect(bootstrap).toContain('rbac-graph-client-secret-recovery.yaml');
    expect(bootstrap).toContain('patch deployments.apps/korenet-akskoreneet-sa-payment-visibility');
  });
});
