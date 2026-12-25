import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('Admin Control Center deploy runbook registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const script = readFileSync(
    join(__dirname, '..', '..', '..', 'Scripts', 'rb_admin_controlcentre_deploy_001.py'),
    'utf8',
  );
  const runbookId = 'RB-ADMIN-CONTROLCENTRE-DEPLOY-001';

  it('registers an executable HIGH customer-visible non-money runbook', () => {
    expect(source).toContain(`const ADMIN_CONTROLCENTRE_DEPLOY_RUNBOOK_ID = '${runbookId}'`);
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_ADMIN_CONTROLCENTRE_DEPLOY', false)");
    const start = source.indexOf('runbookId: ADMIN_CONTROLCENTRE_DEPLOY_RUNBOOK_ID');
    const registration = source.slice(start, start + 1600);
    expect(registration).toContain(`requiredParams: ['uiImage', 'authImage', 'executionIntentObject']`);
    expect(registration).toContain(`movesMoney: false`);
    expect(registration).toContain(`setsCustomerVisible: true`);
    expect(registration).toContain(`implementationStatus: 'READY'`);
  });

  it('binds the audited dispatcher and rollback-capable script', () => {
    const start = source.indexOf('} else if (runbookId === ADMIN_CONTROLCENTRE_DEPLOY_RUNBOOK_ID)');
    const dispatch = source.slice(start, start + 1800);
    expect(start).toBeGreaterThan(0);
    expect(dispatch).toContain("path.join('Scripts', 'rb_admin_controlcentre_deploy_001.py')");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(script).toContain('def desired_portal_rules');
    expect(script).toContain('def desired_superadmin_rules');
    expect(script).toContain('rollbackErrors');
    expect(script).toContain('Required Entra callbacks are not registered');
    expect(script).toContain('onboarddashboard.korenet.cloud');
    expect(script).toContain('Onboarding dashboard auth/status');
  });
});
