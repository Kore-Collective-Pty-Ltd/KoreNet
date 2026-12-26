import {
  CRM_MAIL_SENDER_PROVISION_METADATA,
  CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
  dispatchCrmMailSenderProvisionRunbook,
  evaluateCrmEndpointHealth,
  validateCrmMailSenderProvisionParameters,
} from './crmMailSenderProvisionRunbook';
import type {
  HealthChecker,
  KeyVaultPort,
  KubectlRunner,
  SenderDirectoryChecker,
} from './crmMailSenderProvisionRunbook';

const senderUpn = 'crm.sender@korenet.cloud';
const senderBase64 = Buffer.from(senderUpn).toString('base64');
const parameters = {
  senderUpn,
  operatorIdentity: 'KoreNet CRM operator',
  reason: 'Provision the approved CRM mail sender identity.',
  executionIntentObject: {
    runbookId: CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
    requestedAction: 'PROVISION_CRM_MAIL_SENDER',
    movesMoney: false,
    financialExecution: false,
    verificationOnly: false,
  },
};

function secret(resourceVersion = '1') {
  return {
    apiVersion: 'v1',
    kind: 'Secret',
    metadata: {
      name: 'korenet-secrets',
      namespace: 'default',
      resourceVersion,
    },
    type: 'Opaque',
    data: {
      unrelated: Buffer.from('preserve-me').toString('base64'),
      CRM_MAIL_SENDER_UPN: Buffer.from('previous@korenet.cloud').toString('base64'),
    },
  };
}

function deployment(resourceVersion = '1') {
  return {
    apiVersion: 'apps/v1',
    kind: 'Deployment',
    metadata: { name: 'crm-portal', namespace: 'default', resourceVersion },
    spec: {
      replicas: 2,
      template: {
        metadata: { labels: { app: 'crm-portal', preserved: 'true' } },
        spec: {
          serviceAccountName: 'crm-portal',
          containers: [{
            name: 'crm-portal',
            image: 'korenetsacr.azurecr.io/crm-portal@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
            env: [{ name: 'PRESERVED', value: 'yes' }],
            resources: { limits: { cpu: '1' } },
          }],
        },
      },
    },
  };
}

type FailurePoint =
  | 'key-vault-write'
  | 'secret-write'
  | 'deployment-patch'
  | 'rollout'
  | 'health'
  | 'deployment-rollback'
  | 'secret-rollback'
  | 'key-vault-rollback';

class Harness {
  currentSecret = secret();
  currentDeployment = deployment();
  keyVaultExists = true;
  keyVaultRecoverable = false;
  keyVaultValue: string | undefined = 'previous@korenet.cloud';
  readonly calls: string[] = [];
  readonly failures = new Set<FailurePoint>();
  readonly healthUrls: string[] = [];
  keyVaultWriteCount = 0;
  liveSecretWriteCount = 0;
  liveDeploymentPatchCount = 0;

  readonly keyVault: KeyVaultPort = {
    read: async () => ({
      exists: this.keyVaultExists,
      recoverable: this.keyVaultRecoverable,
      value: this.keyVaultValue,
    }),
    recover: async () => {
      this.calls.push('key-vault-recover');
      this.keyVaultExists = true;
      this.keyVaultRecoverable = false;
    },
    write: async (value) => {
      this.keyVaultWriteCount += 1;
      const rollback = this.keyVaultWriteCount > 1;
      this.calls.push(rollback ? 'key-vault-rollback' : 'key-vault-write');
      if (this.failures.has(rollback ? 'key-vault-rollback' : 'key-vault-write')) {
        throw new Error(`${rollback ? 'key-vault-rollback' : 'key-vault-write'} failed`);
      }
      this.keyVaultExists = true;
      this.keyVaultValue = value;
    },
    beginDelete: async () => {
      this.calls.push('key-vault-delete-rollback');
      if (this.failures.has('key-vault-rollback')) throw new Error('key-vault-rollback failed');
      this.keyVaultExists = false;
      this.keyVaultRecoverable = true;
      this.keyVaultValue = undefined;
    },
  };

  readonly health: HealthChecker = async (url) => {
    this.healthUrls.push(url);
    this.calls.push('health');
    return this.failures.has('health') ? 503 : 200;
  };

  directoryResult = {
    accountEnabled: true,
    licensed: true,
    mailMatches: true,
    upnMatches: true,
  };

  readonly directory: SenderDirectoryChecker = async () => {
    this.calls.push('graph-sender-verification');
    return this.directoryResult;
  };

  readonly kubectl: KubectlRunner = async (args, stdin) => {
    if (args.includes('get') && args.includes('secret')) {
      this.calls.push('secret-get');
      return { status: 0, stdout: JSON.stringify(this.currentSecret), stderr: '' };
    }
    if (args.includes('get') && args.includes('deployment')) {
      this.calls.push('deployment-get');
      return { status: 0, stdout: JSON.stringify(this.currentDeployment), stderr: '' };
    }
    if (args.includes('replace')) {
      if (args.includes('--dry-run=server')) {
        this.calls.push('secret-dry-run');
        return { status: 0, stdout: 'dry-run', stderr: '' };
      }
      this.liveSecretWriteCount += 1;
      const rollback = this.liveSecretWriteCount > 1;
      this.calls.push(rollback ? 'secret-rollback' : 'secret-write');
      if (this.failures.has(rollback ? 'secret-rollback' : 'secret-write')) {
        return { status: 1, stdout: '', stderr: `${rollback ? 'secret-rollback' : 'secret-write'} failed` };
      }
      this.currentSecret = JSON.parse(stdin ?? '{}') as ReturnType<typeof secret>;
      this.currentSecret.metadata.resourceVersion = String(this.liveSecretWriteCount + 1);
      return { status: 0, stdout: 'replaced', stderr: '' };
    }
    if (args.includes('patch')) {
      if (args.includes('--dry-run=server')) {
        this.calls.push('deployment-dry-run');
        return { status: 0, stdout: 'dry-run', stderr: '' };
      }
      this.liveDeploymentPatchCount += 1;
      const rollback = args.includes('--type=merge');
      this.calls.push(rollback ? 'deployment-rollback' : 'deployment-patch');
      if (this.failures.has(rollback ? 'deployment-rollback' : 'deployment-patch')) {
        return { status: 1, stdout: '', stderr: `${rollback ? 'deployment-rollback' : 'deployment-patch'} failed` };
      }
      const patchArg = args[args.indexOf('-p') + 1] ?? '{}';
      const patch = JSON.parse(patchArg) as {
        spec?: { template?: ReturnType<typeof deployment>['spec']['template'] };
      };
      if (rollback && patch.spec?.template) {
        this.currentDeployment.spec.template = patch.spec.template;
      } else {
        const container = this.currentDeployment.spec.template.spec.containers[0];
        container.env = [
          ...container.env.filter((entry) => entry.name !== 'MAIL_SENDER_UPN'),
          {
            name: 'MAIL_SENDER_UPN',
            valueFrom: {
              secretKeyRef: { name: 'korenet-secrets', key: 'CRM_MAIL_SENDER_UPN' },
            },
          },
        ] as typeof container.env;
      }
      this.currentDeployment.metadata.resourceVersion = String(this.liveDeploymentPatchCount + 1);
      return { status: 0, stdout: 'patched', stderr: '' };
    }
    if (args.includes('rollout')) {
      const rollback = this.calls.includes('deployment-rollback');
      this.calls.push(rollback ? 'rollback-rollout' : 'rollout');
      if (!rollback && this.failures.has('rollout')) {
        return { status: 1, stdout: '', stderr: 'rollout failed' };
      }
      return { status: 0, stdout: 'rolled out', stderr: '' };
    }
    return { status: 1, stdout: '', stderr: `unexpected kubectl call: ${args.join(' ')}` };
  };
}

describe('CRM mail sender provisioning runbook', () => {
  it('accepts only the exact ready CRM endpoint on port 8080', () => {
    const base = {
      kind: 'Endpoints',
      metadata: { name: 'crm-portal', namespace: 'default' },
    };
    expect(evaluateCrmEndpointHealth(JSON.stringify({
      ...base,
      subsets: [{ addresses: [{ ip: '10.0.0.1' }], ports: [{ port: 8080 }] }],
    }))).toBe(200);
    expect(evaluateCrmEndpointHealth(JSON.stringify({
      ...base,
      subsets: [{ notReadyAddresses: [{ ip: '10.0.0.1' }], ports: [{ port: 8080 }] }],
    }))).toBe(503);
    expect(evaluateCrmEndpointHealth(JSON.stringify({
      ...base,
      subsets: [{ addresses: [{ ip: '10.0.0.1' }], ports: [{ port: 8081 }] }],
    }))).toBe(503);
    expect(() => evaluateCrmEndpointHealth(JSON.stringify({
      ...base,
      metadata: { name: 'other', namespace: 'default' },
      subsets: [{ addresses: [{ ip: '10.0.0.1' }], ports: [{ port: 8080 }] }],
    }))).toThrow(/contract is invalid/);
  });

  it('pins the complete fixed scope', () => {
    expect(CRM_MAIL_SENDER_PROVISION_METADATA).toEqual({
      keyVaultUrl: 'https://koreconfigsa.vault.azure.net',
      keyVaultSecret: 'CRM-MAIL-SENDER-UPN',
      namespace: 'default',
      kubernetesSecret: 'korenet-secrets',
      kubernetesSecretKey: 'CRM_MAIL_SENDER_UPN',
      deployment: 'crm-portal',
      container: 'crm-portal',
      environmentVariable: 'MAIL_SENDER_UPN',
      healthUrl: 'kubernetes://default/endpoints/crm-portal?port=8080',
      publicHealthUrl: 'https://crm.korenet.cloud/health',
    });
  });

  it.each([
    [{ ...parameters, senderUpn: 'CRM.Sender@korenet.cloud' }, /lowercase/],
    [{ ...parameters, senderUpn: 'crm.sender@example.com' }, /@korenet\.cloud/],
    [{ ...parameters, extra: 'forbidden' }, /unsupported parameters/],
    [{ ...parameters, execute: 'true' }, /execute must be a boolean/],
    [{ ...parameters, executionIntentObject: { ...parameters.executionIntentObject, requestedAction: 'OTHER' } }, /PROVISION_CRM_MAIL_SENDER/],
    [{ ...parameters, executionIntentObject: { ...parameters.executionIntentObject, movesMoney: true } }, /prohibit financial execution/],
    [{ ...parameters, executionIntentObject: { ...parameters.executionIntentObject, verificationOnly: true } }, /verificationOnly must be false/],
    [{ ...parameters, executionIntentObject: { ...parameters.executionIntentObject, extra: false } }, /unsupported executionIntentObject/],
  ])('rejects invalid or unbound parameters', (candidate, expected) => {
    expect(validateCrmMailSenderProvisionParameters(
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      candidate,
    )).toMatch(expected);
  });

  it('server-dry-runs both Kubernetes writes without mutation or rollout', async () => {
    const harness = new Harness();
    const beforeSecret = JSON.stringify(harness.currentSecret);
    const beforeDeployment = JSON.stringify(harness.currentDeployment);
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '11111111-1111-4111-8111-111111111111',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      parameters,
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({ mode: 'DRY_RUN', mutations: 0 });
    expect(harness.calls).toEqual([
      'graph-sender-verification', 'secret-get', 'deployment-get',
      'secret-dry-run', 'deployment-dry-run',
    ]);
    expect(harness.keyVaultValue).toBe('previous@korenet.cloud');
    expect(JSON.stringify(harness.currentSecret)).toBe(beforeSecret);
    expect(JSON.stringify(harness.currentDeployment)).toBe(beforeDeployment);
  });

  it('executes fully while preserving unrelated Secret keys, image, and pod config', async () => {
    const harness = new Harness();
    const originalImage = harness.currentDeployment.spec.template.spec.containers[0].image;
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '22222222-2222-4222-8222-222222222222',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      { ...parameters, execute: true },
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail)).toMatchObject({
      mode: 'EXECUTE', verified: true, healthStatus: 200, secretValuesExposed: false,
    });
    expect(harness.healthUrls).toEqual([
      'kubernetes://default/endpoints/crm-portal?port=8080',
    ]);
    expect(harness.keyVaultValue).toBe(senderUpn);
    expect(harness.currentSecret.data.unrelated).toBe(Buffer.from('preserve-me').toString('base64'));
    expect(harness.currentSecret.data.CRM_MAIL_SENDER_UPN).toBe(senderBase64);
    const container = harness.currentDeployment.spec.template.spec.containers[0];
    expect(container.image).toBe(originalImage);
    expect(container.resources).toEqual({ limits: { cpu: '1' } });
    expect(container.env).toContainEqual({ name: 'PRESERVED', value: 'yes' });
    expect(container.env).toContainEqual({
      name: 'MAIL_SENDER_UPN',
      valueFrom: { secretKeyRef: { name: 'korenet-secrets', key: 'CRM_MAIL_SENDER_UPN' } },
    });
  });

  it.each([
    ['key-vault-write', ['key-vault-rollback']],
    ['secret-write', ['key-vault-rollback']],
    ['deployment-patch', ['secret-rollback', 'key-vault-rollback']],
    ['rollout', ['deployment-rollback', 'secret-rollback', 'key-vault-rollback']],
    ['health', ['deployment-rollback', 'secret-rollback', 'key-vault-rollback']],
  ] as Array<[FailurePoint, string[]]>)('rolls back completed surfaces after %s failure', async (failurePoint, expectedRollback) => {
    const harness = new Harness();
    const originalSecret = JSON.parse(JSON.stringify(harness.currentSecret));
    const originalTemplate = JSON.parse(JSON.stringify(harness.currentDeployment.spec.template));
    harness.failures.add(failurePoint);
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '33333333-3333-4333-8333-333333333333',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      { ...parameters, execute: true },
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    expect(result.status).toBe('FAILED');
    expect(harness.keyVaultValue).toBe('previous@korenet.cloud');
    expect(harness.currentSecret.data).toEqual(originalSecret.data);
    expect(harness.currentDeployment.spec.template).toEqual(originalTemplate);
    for (const operation of expectedRollback) expect(harness.calls).toContain(operation);
    expect(JSON.parse(result.stderrTail).rollback).toMatchObject({ succeeded: true, failures: [] });
  });

  it('begins deletion when rollback follows creation of a previously absent Key Vault secret', async () => {
    const harness = new Harness();
    harness.keyVaultExists = false;
    harness.keyVaultValue = undefined;
    harness.failures.add('secret-write');
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '44444444-4444-4444-8444-444444444444',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      { ...parameters, execute: true },
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    expect(result.status).toBe('FAILED');
    expect(harness.calls).toContain('key-vault-delete-rollback');
    expect(harness.keyVaultExists).toBe(false);
  });

  it('recovers a soft-deleted secret before writing and restores deleted state on rollback', async () => {
    const harness = new Harness();
    harness.keyVaultExists = false;
    harness.keyVaultRecoverable = true;
    harness.keyVaultValue = undefined;
    harness.failures.add('secret-write');
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '45454545-4545-4545-8545-454545454545',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      { ...parameters, execute: true },
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    expect(result.status).toBe('FAILED');
    expect(harness.calls).toContain('key-vault-recover');
    expect(harness.calls).toContain('key-vault-delete-rollback');
    expect(harness.keyVaultExists).toBe(false);
    expect(harness.keyVaultRecoverable).toBe(true);
  });

  it('reports every rollback failure explicitly', async () => {
    const harness = new Harness();
    harness.failures.add('health');
    harness.failures.add('deployment-rollback');
    harness.failures.add('secret-rollback');
    harness.failures.add('key-vault-rollback');
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '55555555-5555-4555-8555-555555555555',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      { ...parameters, execute: true },
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    const diagnostic = JSON.parse(result.stderrTail) as {
      rollback: { succeeded: boolean; failures: string[] };
    };
    expect(result.status).toBe('FAILED');
    expect(diagnostic.rollback.succeeded).toBe(false);
    expect(diagnostic.rollback.failures).toHaveLength(3);
    expect(diagnostic.rollback.failures.join(' ')).toMatch(/deployment rollback failed/);
    expect(diagnostic.rollback.failures.join(' ')).toMatch(/Kubernetes Secret rollback failed/);
    expect(diagnostic.rollback.failures.join(' ')).toMatch(/Key Vault rollback failed/);
  });

  it.each(['dry-run', 'execute', 'failure'])('never leaks sender or base64 in %s output', async (mode) => {
    const harness = new Harness();
    if (mode === 'failure') harness.failures.add('health');
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '66666666-6666-4666-8666-666666666666',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      mode === 'dry-run' ? parameters : { ...parameters, execute: true },
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    const output = `${result.stdoutTail}${result.stderrTail}`;
    expect(output).not.toContain(senderUpn);
    expect(output).not.toContain(senderBase64);
    expect(output).toMatch(/senderSha256|health verification failed/);
  });

  it.each([
    ['disabled', { accountEnabled: false }],
    ['unlicensed', { licensed: false }],
    ['mail mismatch', { mailMatches: false }],
    ['UPN mismatch', { upnMatches: false }],
  ])('fails before mutations when the Graph sender is %s', async (_label, override) => {
    const harness = new Harness();
    harness.directoryResult = { ...harness.directoryResult, ...override };
    const result = await dispatchCrmMailSenderProvisionRunbook(
      '77777777-7777-4777-8777-777777777777',
      CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID,
      { ...parameters, execute: true },
      harness.kubectl,
      harness.keyVault,
      harness.health,
      harness.directory,
    );
    expect(result.status).toBe('FAILED');
    expect(JSON.parse(result.stderrTail)).toMatchObject({
      stage: 'graph-sender-verification',
      rollback: { attempted: false },
    });
    expect(harness.calls).toEqual(['graph-sender-verification']);
  });
});
