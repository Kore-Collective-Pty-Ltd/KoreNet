import fs from 'node:fs';
import path from 'node:path';

const runbookId = 'RB-KCM1-FRONTEND-DEPLOY-001';

describe('KCM1 frontend deployment runbook registration', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const handler = fs.readFileSync(path.join(__dirname, 'kcm1FrontendDeployRunbook.ts'), 'utf8');
  const spec = fs.readFileSync(
    path.resolve(__dirname, '..', '..', '..', 'docs', 'runbooks', `${runbookId}.yaml`),
    'utf8',
  );

  test('registers an executable HIGH customer-visible, non-money runbook', () => {
    expect(source).toContain(`runbookId: KCM1_FRONTEND_DEPLOY_RUNBOOK_ID`);
    expect(source).toContain(`disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_KCM1_FRONTEND_DEPLOY', false)`);
    expect(source).toContain(`executionPath: 'in-process-kubernetes-ingress-patch'`);
    expect(source).toContain(`movesMoney: false`);
    expect(source).toContain(`setsCustomerVisible: true`);
    expect(source).toContain(`risk: 'HIGH'`);
    expect(source).toContain(`implementationStatus: 'READY'`);
    expect(source).toContain(`kcm1-controlcenter-bridge:80 -> kcm1-frontend:80 transition`);
    expect(source).not.toContain(`crm-portal:8080 -> kcm1-controlcenter-bridge:80 transition`);
  });

  test('binds the real dispatcher into the audited execution chain', () => {
    expect(source).toContain(`runbookId === KCM1_FRONTEND_DEPLOY_RUNBOOK_ID`);
    expect(source).toContain(`dispatchKcm1FrontendDeployRunbook(corrId, runbookId, parameters)`);
    expect(source).toContain(`event: 'RUNBOOK_EXECUTION_FAILED'`);
    // main emits the completion event via a ternary (RUNBOOK_EXECUTION_ACCEPTED/COMPLETED),
    // so assert the constant rather than an exact `event:` literal.
    expect(source).toContain(`'RUNBOOK_EXECUTION_COMPLETED'`);
    expect(source).toContain(`'korenet-infrastructure-errors'`);
  });

  test('enforces exact target, compare-and-swap, public verification and rollback', () => {
    expect(handler).toContain(`const ALLOWED_INGRESS = 'korenet-kcm1'`);
    expect(handler).toContain(`const PREVIOUS_SERVICE = 'kcm1-controlcenter-bridge'`);
    expect(handler).toContain(`const TARGET_SERVICE = 'kcm1-frontend'`);
    expect(handler).toContain(`{ op: 'test'`);
    expect(handler).toContain(`verifyPublicSurface`);
    expect(handler).toContain(`rollback`);
    expect(handler).toContain(`RB-KCM1-PAYROLL-READINESS-001`);
  });

  test('documents every mandatory governance gate', () => {
    expect(spec).toContain(`name: ${runbookId}`);
    expect(spec).toContain(`pnrPreflight: required`);
    expect(spec).toContain(`rs256ApprovalEnvelope: required`);
    expect(spec).toContain(`singleUseNonce: required`);
    expect(spec).toContain(`exactConfirmationPhrase: required`);
    expect(spec).toContain(`enabled: true`);
    expect(spec).toContain(`topic: korenet-infrastructure-errors`);
  });
});
