import {
  dispatchKcm1FrontendImageRolloutRunbook,
  KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID,
  type CommandRunner,
} from './kcm1FrontendImageRolloutRunbook';
import fs from 'node:fs';
import path from 'node:path';

const targetImage = `korenetsacr.azurecr.io/korenet/kcm1-frontend@sha256:${'a'.repeat(64)}`;
const rollbackImage = `korenetsacr.azurecr.io/korenet/kcm1-frontend@sha256:${'b'.repeat(64)}`;
const parameters = {
  image: targetImage,
  rollbackImage,
  sourceCommit: 'cadf6b5b4a141c2a9035c20f61576eb31bdd20ba',
  autoRollbackOnFailure: true,
  execute: true,
  executionIntentObject: {
    runbookId: KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'ROLLOUT_KCM1_FRONTEND_IMAGE',
    requestedBy: 'bryan-maiden',
    movesMoney: false,
    setsCustomerVisible: true,
  },
};

function podList(image = rollbackImage): string {
  return JSON.stringify({
    items: [{
      status: {
        conditions: [{ type: 'Ready', status: 'True' }],
        containerStatuses: [{
          name: 'kcm1-frontend',
          ready: true,
          imageID: `docker-pullable://${image}`,
        }],
      },
    }],
  });
}

test('applies the digest, requires 2/2 readiness, and verifies the public bundle', () => {
  const calls: Array<{ command: string; args: string[] }> = [];
  const runner: CommandRunner = (command, args) => {
    calls.push({ command, args });
    const joined = args.join(' ');
    if (joined.includes('get pods')) return { status: 0, stdout: podList(), stderr: '' };
    if (joined.includes('jsonpath={.spec.template')) return { status: 0, stdout: targetImage, stderr: '' };
    if (joined.includes('jsonpath={.status.replicas}')) return { status: 0, stdout: '2,2,2,2', stderr: '' };
    if (command === 'wget' && args.at(-1)?.endsWith('/health')) {
      return { status: 0, stdout: '{"status":"healthy"}', stderr: '' };
    }
    if (command === 'wget' && args.at(-1)?.endsWith('/payroll-readiness')) {
      return { status: 0, stdout: '<script src="/static/js/main.hash.js"></script>', stderr: '' };
    }
    if (command === 'wget') {
      return {
        status: 0,
        stdout: 'payroll-readiness KCM1 & KCM2 Payroll Readiness RB-KCM1-PAYROLL-READINESS-001 STOP CONDITION /api/trading/readiness /api/kcm2/data-sources Monitored datasource status Aggregate values remain undisclosed authenticated records remain in the Trading Platform trading.korenet.cloud',
        stderr: '',
      };
    }
    return { status: 0, stdout: 'ok', stderr: '' };
  };

  const result = dispatchKcm1FrontendImageRolloutRunbook(
    'corr', KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID, parameters, runner,
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('replicas=2,2,2,2');
  expect(calls.some((call) => call.args.includes('--dry-run=server'))).toBe(true);
  expect(calls.some((call) => call.args.join(' ').includes(targetImage))).toBe(true);
});

test('rejects a rollback digest not attested by a Ready pod', () => {
  const runner: CommandRunner = (_command, args) => args.includes('pods')
    ? { status: 0, stdout: podList(targetImage), stderr: '' }
    : { status: 0, stdout: '', stderr: '' };

  const result = dispatchKcm1FrontendImageRolloutRunbook(
    'corr', KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID, parameters, runner,
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('not attested');
});

test('dry-run records the exact plan without mutating the deployment', () => {
  const calls: string[][] = [];
  const runner: CommandRunner = (_command, args) => {
    calls.push(args);
    return args.includes('pods')
      ? { status: 0, stdout: podList(), stderr: '' }
      : { status: 0, stdout: '', stderr: '' };
  };

  const result = dispatchKcm1FrontendImageRolloutRunbook(
    'corr',
    KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID,
    { ...parameters, execute: false },
    runner,
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(calls.some((args) => args.includes('patch'))).toBe(false);
});

test('rolls back to the attested digest when public verification fails', () => {
  const calls: string[][] = [];
  const runner: CommandRunner = (command, args) => {
    calls.push(args);
    const joined = args.join(' ');
    if (joined.includes('get pods')) return { status: 0, stdout: podList(), stderr: '' };
    if (joined.includes('jsonpath={.spec.template')) return { status: 0, stdout: targetImage, stderr: '' };
    if (joined.includes('jsonpath={.status.replicas}')) return { status: 0, stdout: '2,2,2,2', stderr: '' };
    if (command === 'wget' && args.at(-1)?.endsWith('/health')) {
      return { status: 0, stdout: '{"status":"healthy"}', stderr: '' };
    }
    if (command === 'wget' && args.at(-1)?.endsWith('/payroll-readiness')) {
      return { status: 0, stdout: '<script src="/static/js/main.hash.js"></script>', stderr: '' };
    }
    if (command === 'wget') return { status: 0, stdout: 'incomplete bundle', stderr: '' };
    return { status: 0, stdout: 'ok', stderr: '' };
  };

  const result = dispatchKcm1FrontendImageRolloutRunbook(
    'corr', KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID, parameters, runner, () => undefined,
  );

  expect(result.status).toBe('FAILED');
  expect(result.exitCode).not.toBe(0);
  expect(result.stderrTail).toContain('rollback succeeded');
  expect(calls.some((args) => args.join(' ').includes(`${rollbackImage}`))).toBe(true);
});

test.each([
  ['floating target', { image: 'korenetsacr.azurecr.io/korenet/kcm1-frontend:latest' }],
  ['same rollback', { image: rollbackImage }],
  ['wrong source', { sourceCommit: 'wrong' }],
  ['rollback disabled', { autoRollbackOnFailure: false }],
  ['wrong intent', { executionIntentObject: { ...parameters.executionIntentObject, requestedAction: 'OTHER' } }],
])('fails closed for %s', (_name, override) => {
  const result = dispatchKcm1FrontendImageRolloutRunbook(
    'corr', KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID, { ...parameters, ...override },
  );
  expect(result.status).toBe('FAILED');
});

test('is registered as an armed, approval-gated, exact-target rollout', () => {
  const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const spec = fs.readFileSync(
    path.resolve(__dirname, '../../../docs/runbooks/RB-KCM1-FRONTEND-IMAGE-ROLLOUT-002.yaml'),
    'utf8',
  );

  expect(index).toContain("runbookId: KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID");
  expect(index).toContain("eligibleOnlyAfterArming: true");
  expect(index).toContain("executionIntentRequired: true");
  expect(index).toContain("requiredParams: ['image', 'rollbackImage', 'sourceCommit', 'autoRollbackOnFailure', 'executionIntentObject']");
  expect(spec).toContain('pnrPreflight: required');
  expect(spec).toContain('rs256ApprovalEnvelope: required');
  expect(spec).toContain('singleUseNonce: required');
  expect(spec).toContain('namespace: default');
  expect(spec).toContain('deployment: kcm1-frontend');
  expect(spec).toContain('forbiddenBundleSignals:');
  expect(spec).toContain('trading.korenet.cloud');
});