import {
  dispatchKcm1FrontendDeployRunbook,
  KCM1_FRONTEND_DEPLOY_RUNBOOK_ID,
  type HttpRunner,
  type KubectlRunner,
} from './kcm1FrontendDeployRunbook';

const parameters = {
  namespace: 'default',
  ingress: 'korenet-kcm1',
  sourceCommit: 'fe444094f3',
  previousBackend: { service: 'crm-portal', port: 8080 },
  targetBackend: { service: 'kcm1-controlcenter-bridge', port: 80 },
  verificationPaths: ['/', '/health', '/payroll-readiness'],
  expectedBundleSignals: [
    'payroll-readiness',
    'KCM1 Payroll Readiness',
    'RB-KCM1-PAYROLL-READINESS-001',
    'STOP CONDITION',
  ],
  rollbackOnFailure: true,
};

function ingress(service: string, port: number, decoyFirst = false): string {
  const decoy = {
    host: 'other.example',
    http: { paths: [{ path: '/', backend: { service: { name: 'decoy', port: { number: 80 } } } }] },
  };
  const target = {
    host: 'kcm1.korenet.cloud',
    http: {
      paths: [
        { path: '/health-only', backend: { service: { name: 'ignore', port: { number: 80 } } } },
        { path: '/', backend: { service: { name: service, port: { number: port } } } },
      ],
    },
  };
  return JSON.stringify({ spec: { rules: decoyFirst ? [decoy, target] : [target] } });
}

function successfulHttp(): HttpRunner {
  return (url) => {
    if (url.endsWith('/health')) return { status: 0, stdout: '{"status":"healthy"}', stderr: '' };
    if (url.endsWith('/payroll-readiness')) {
      return { status: 0, stdout: '<script src="/static/js/main.hash.js"></script>', stderr: '' };
    }
    return {
      status: 0,
      stdout: 'payroll-readiness KCM1 Payroll Readiness RB-KCM1-PAYROLL-READINESS-001 STOP CONDITION',
      stderr: '',
    };
  };
}

test('patches the exact KCM1 host/root path and verifies the public bundle', () => {
  let reads = 0;
  const calls: string[][] = [];
  const runner: KubectlRunner = (args) => {
    calls.push(args);
    if (args.includes('get')) {
      const firstRead = reads++ === 0;
      return {
        status: 0,
        stdout: ingress(firstRead ? 'crm-portal' : 'kcm1-controlcenter-bridge', firstRead ? 8080 : 80, true),
        stderr: '',
      };
    }
    return { status: 0, stdout: 'patched', stderr: '' };
  };

  const result = dispatchKcm1FrontendDeployRunbook(
    'corr', KCM1_FRONTEND_DEPLOY_RUNBOOK_ID, parameters, runner, successfulHttp(), () => undefined,
  );

  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('APPLIED');
  const patch = calls.find((call) => call.includes('patch'))?.at(-1) ?? '';
  expect(patch).toContain('/spec/rules/1/http/paths/1/backend/service/name');
  expect(patch).toContain('"op":"test"');
});

test('rejects an unexpected current backend without mutation', () => {
  let patched = false;
  const runner: KubectlRunner = (args) => {
    if (args.includes('patch')) patched = true;
    return { status: 0, stdout: ingress('cardportal', 8080), stderr: '' };
  };

  const result = dispatchKcm1FrontendDeployRunbook(
    'corr', KCM1_FRONTEND_DEPLOY_RUNBOOK_ID, parameters, runner, successfulHttp(),
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('refusing unexpected current backend');
  expect(patched).toBe(false);
});

test('rolls back when public bundle verification never converges', () => {
  let reads = 0;
  const patches: string[] = [];
  const runner: KubectlRunner = (args) => {
    if (args.includes('get')) {
      const firstRead = reads++ === 0;
      return {
        status: 0,
        stdout: ingress(firstRead ? 'crm-portal' : 'kcm1-controlcenter-bridge', firstRead ? 8080 : 80),
        stderr: '',
      };
    }
    patches.push(args.at(-1) ?? '');
    return { status: 0, stdout: 'patched', stderr: '' };
  };
  const http: HttpRunner = () => ({ status: 1, stdout: '', stderr: 'not ready' });

  const result = dispatchKcm1FrontendDeployRunbook(
    'corr', KCM1_FRONTEND_DEPLOY_RUNBOOK_ID, parameters, runner, http, () => undefined,
  );

  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback succeeded');
  expect(patches).toHaveLength(2);
  expect(patches[1]).toContain('crm-portal');
});

test('requires the complete context-bound parameter set', () => {
  const runner: KubectlRunner = () => ({ status: 0, stdout: ingress('crm-portal', 8080), stderr: '' });
  const result = dispatchKcm1FrontendDeployRunbook(
    'corr', KCM1_FRONTEND_DEPLOY_RUNBOOK_ID, { ...parameters, sourceCommit: 'wrong' }, runner, successfulHttp(),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('sourceCommit');
});

test('is idempotent only when the public surface also verifies', () => {
  const runner: KubectlRunner = () => ({
    status: 0,
    stdout: ingress('kcm1-controlcenter-bridge', 80),
    stderr: '',
  });
  const result = dispatchKcm1FrontendDeployRunbook(
    'corr', KCM1_FRONTEND_DEPLOY_RUNBOOK_ID, parameters, runner, successfulHttp(),
  );
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('IDEMPOTENT');
});
