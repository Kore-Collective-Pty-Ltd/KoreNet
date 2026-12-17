import fs from 'node:fs';
import path from 'node:path';
import {
  bobExecutorKeyvaultMountRegistration,
  BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID,
  BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT,
} from './bobExecutorKeyvaultMountRegistration';

const root = path.resolve(__dirname, '../../..');
const read = (file: string) => fs.readFileSync(path.join(root, file), 'utf8');

test.each([undefined, '', 'false', 'TRUE', '1'])('mount registration remains disabled for %s', value => {
  const result = bobExecutorKeyvaultMountRegistration({ RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT: value });
  expect(result.disabledForExecution).toBe(true);
  expect(result).toMatchObject({
    pnrPreflightRequired: true, approvalEnvelopeRequired: true,
    executionIntentRequired: true, durableNonceRequired: true, movesMoney: false,
  });
});

test('registry and actual dispatcher retain common gates and asynchronous execution', () => {
  const index = read('Tools/runbook-executor/src/index.ts');
  expect(index.match(/\.\.\.bobExecutorKeyvaultMountRegistration\(\)/g)).toHaveLength(2);
  const start = index.indexOf('} else if (runbookId === BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID)');
  expect(start).toBeGreaterThan(0);
  const branch = index.slice(start, index.indexOf('} else if', start + 1));
  expect(branch).toContain('await dispatchSimplePythonRunbookAsync(');
  expect(branch).toContain('BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT, corrId, confirmationPhrase, runbookId, parameters');
  expect(branch).toContain("'korenet-infrastructure-errors'");
  expect(branch).toContain('throw new Error(');
  expect(bobExecutorKeyvaultMountRegistration({ RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT: 'true' }).confirmationPhrase)
    .toBe(`CONFIRM RUNBOOK EXECUTION: ${BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID}`);
});

test('enabled production descriptor is active and implemented, not an inert placeholder', () => {
  const descriptor = bobExecutorKeyvaultMountRegistration({
    RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT: 'true',
  });
  expect(descriptor).toMatchObject({
    registered: true, disabledForExecution: false, executable: true,
    registrationStatus: 'ACTIVE', implementationStatus: 'READY',
    executionPath: 'python-script', eligibleOnlyAfterArming: true,
    pnrPreflightRequired: true, approvalEnvelopeRequired: true,
    durableNonceRequired: true,
  });
  expect(fs.existsSync(path.join(root, descriptor.scriptPath))).toBe(true);
});

test('build surfaces package only reference artifacts and adapter, not credentials', () => {
  for (const file of [
    BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT,
    `config/runbooks/${BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID}.yaml`,
    'deploy/k8s/mcp-bob/executor-keyvault.proposal.yaml',
    'deploy/k8s/mcp-bob/executor-keyvault.deployment.proposal.yaml',
  ]) {
    expect(read('Tools/runbook-executor/Dockerfile')).toContain(`COPY ${file}`);
    expect(read('Scripts/deploy/stage-runbook-executor-context.ps1')).toContain(`Copy-RepoPath "${file}"`);
  }
  expect(read(`config/runbooks/${BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID}.yaml`))
    .toContain('deletesVaultOrSecretObjects: false');
});
