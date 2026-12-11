import fs from 'node:fs';
import path from 'node:path';
import {
  ingressAtomicRolloutRegistration,
  INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID,
  INGRESS_ATOMIC_ROLLOUT_SCRIPT,
} from './ingressAtomicRolloutRegistration';

const root = path.resolve(__dirname, '../../..');
const read = (file: string) => fs.readFileSync(path.join(root, file), 'utf8');

test.each([undefined, '', 'false', 'TRUE', '1'])('registration fails closed for enable value %s', value => {
  const result = ingressAtomicRolloutRegistration({ RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT: value });
  expect(result.disabledForExecution).toBe(true);
  expect(result).toMatchObject({
    eligibleOnlyAfterArming: true, executionIntentRequired: true,
    pnrPreflightRequired: true, approvalEnvelopeRequired: true, durableNonceRequired: true,
    movesMoney: false, setsCustomerVisible: true,
  });
});

test('explicit enablement does not alter required approval and target contract', () => {
  const result = ingressAtomicRolloutRegistration({ RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT: 'true' });
  expect(result.disabledForExecution).toBe(false);
  expect(result.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID}`);
  expect(result.scriptPath).toBe(INGRESS_ATOMIC_ROLLOUT_SCRIPT);
  expect(result.requiredParams).toContain('verificationReceiptSha256');
  expect(result.approvalEnvelopeRequired).toBe(true);
});

test('both registry surfaces share the descriptor and actual dispatch is asynchronous', () => {
  const index = read('Tools/runbook-executor/src/index.ts');
  expect(index.match(/\.\.\.ingressAtomicRolloutRegistration\(\)/g)).toHaveLength(2);
  const start = index.indexOf('} else if (runbookId === INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID)');
  expect(start).toBeGreaterThan(0);
  const branch = index.slice(start, index.indexOf('} else if', start + 1));
  expect(branch).toContain('await dispatchSimplePythonRunbookAsync(');
  expect(branch).toContain('INGRESS_ATOMIC_ROLLOUT_SCRIPT, corrId, confirmationPhrase, runbookId, parameters');
  expect(branch).toContain("'korenet-infrastructure-errors'");
  expect(branch).toContain('throw new Error(');
});

test('canonical packaging contains the script/spec and leaves RBAC untouched', () => {
  const dockerfile = read('Tools/runbook-executor/Dockerfile');
  const staging = read('Scripts/deploy/stage-runbook-executor-context.ps1');
  for (const file of [INGRESS_ATOMIC_ROLLOUT_SCRIPT, `config/runbooks/${INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID}.yaml`]) {
    expect(dockerfile).toContain(`COPY ${file}`);
    expect(staging).toContain(`Copy-RepoPath "${file}"`);
  }
  const spec = read(`config/runbooks/${INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID}.yaml`);
  expect(spec).toContain('disabledForExecution: false');
  expect(spec).toContain('amendedBy: owner-directive-2026-11-22');
  expect(spec).toContain('executablePosture: live-production');
  expect(spec).toContain('modifiesRbac: false');
});
