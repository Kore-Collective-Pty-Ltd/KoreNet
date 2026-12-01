import fs from 'node:fs';
import path from 'node:path';

const runbookId = 'RB-KCM1-PAYROLL-READINESS-001';

describe('KCM1 payroll readiness runbook registration', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const dispatch = source.slice(
    source.indexOf('function dispatchKcm1PayrollReadiness'),
    source.indexOf('function dispatchKcm1PayrollReadiness') + 3000,
  );
  const script = fs.readFileSync(
    path.join(__dirname, '..', '..', '..', 'Scripts', 'rb_kcm1_payroll_readiness_001.py'),
    'utf8',
  );
  const spec = fs.readFileSync(
    path.resolve(__dirname, '..', '..', '..', 'docs', 'runbooks', `${runbookId}.yaml`),
    'utf8',
  );

  test('registers an executable verification-only, non-money, non-customer-visible runbook', () => {
    expect(source).toContain('runbookId: KCM1_PAYROLL_READINESS_RUNBOOK_ID');
    expect(source).toContain("const KCM1_PAYROLL_READINESS_RUNBOOK_ID = 'RB-KCM1-PAYROLL-READINESS-001'");
    expect(source).toContain(`scriptPath: 'Scripts/rb_kcm1_payroll_readiness_001.py'`);
    expect(source).toContain('specPath: \'docs/runbooks/RB-KCM1-PAYROLL-READINESS-001.yaml\'');
    expect(source).toContain('verificationOnly: true');
    expect(source).toContain('forcedDryRun: true');
    expect(source).toContain('movesMoney: false');
    expect(source).toContain('setsCustomerVisible: false');
    expect(source).toContain("registrationStatus: 'ACTIVE'");
    expect(source).toContain("implementationStatus: 'READY'");
  });

  test('binds the read-only dispatcher with forced dry-run + verification-only env', () => {
    expect(source).toContain('dispatchKcm1PayrollReadiness(runbookId, corrId)');
    expect(source).toContain("'korenet-infrastructure-errors'");
    expect(source).toContain("'RUNBOOK_EXECUTION_FAILED'");
    expect(source).toContain("'RUNBOOK_EXECUTION_COMPLETED'");
    // Dedicated branch must precede the generic script-runbook dispatch.
    const dedicated = source.indexOf('runbookId === KCM1_PAYROLL_READINESS_RUNBOOK_ID');
    const generic = source.indexOf('else if (SCRIPT_RUNBOOK_SCRIPTS[runbookId])');
    expect(dedicated).toBeGreaterThan(-1);
    expect(generic).toBeGreaterThan(-1);
    expect(dedicated).toBeLessThan(generic);
    expect(dispatch).toContain("KORENET_DRY_RUN: '1'");
    expect(dispatch).toContain("KORENET_VERIFICATION_ONLY: '1'");
    expect(dispatch).toContain('rb_kcm1_payroll_readiness_001.py');
    expect(dispatch).toContain('assertHandlerPresent(scriptPath, runbookId)');
  });

  test('script is verification-only and performs read-only probes', () => {
    expect(script).toContain('RUNBOOK_ID = "RB-KCM1-PAYROLL-READINESS-001"');
    expect(script).toContain('KORENET_DRY_RUN');
    expect(script).toContain('KORENET_VERIFICATION_ONLY');
    expect(script).toContain('https://kcm1.korenet.cloud');
    expect(script).toContain('payroll_config_locked');
    expect(script).toContain('api/v1/payroll/roster/export');
    expect(script).toContain('api/payroll/benefits/summary');
    expect(script).toContain('api/payroll/m365-status');
    expect(script).toContain('api/payroll/runs');
    expect(script).toContain('korenet-compliance-errors');
    expect(script).toContain('PAYROLL_READINESS_BLOCKED');
    // No state-changing verbs anywhere in the handler.
    expect(script).not.toMatch(/requests\.(post|put|delete|patch)/i);
    expect(script).not.toContain('method="POST"');
    expect(script).not.toContain('method="DELETE"');
    expect(script).not.toContain('method="PUT"');
  });

  test('documents every mandatory governance gate in the spec', () => {
    expect(spec).toContain('runbookId: RB-KCM1-PAYROLL-READINESS-001');
    expect(spec).toContain('moneyMovement: false');
    expect(spec).toContain('payrollExecution: false');
    expect(spec).toContain('blastRadius: read-only');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('failClosed: true');
    expect(spec).toContain('korenet-compliance-errors');
    expect(spec).toContain('unavailable or returns 503');
  });
});
