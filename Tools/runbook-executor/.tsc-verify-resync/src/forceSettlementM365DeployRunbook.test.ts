import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('force settlement M365 deployment runbook registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const runbookId = 'RB-FORCE-SETTLEMENT-M365-DEPLOY-001';

  it('registers the complete fail-closed metadata contract', () => {
    expect(source).toContain(`const FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID = '${runbookId}'`);
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_FORCE_SETTLEMENT_M365_DEPLOY', false)");
    expect(source).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${runbookId}'`);

    const detailsStart = source.indexOf("scriptPath: 'Scripts/rb_force_settlement_m365_deploy_001.py'");
    expect(detailsStart).toBeGreaterThan(0);
    const details = source.slice(detailsStart, detailsStart + 1800);
    expect(details).toContain('movesMoney: false');
    expect(details).toContain('setsCustomerVisible: false');
    expect(details).toContain('idempotent: true');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain("risk: 'HIGH'");
    expect(details).toContain('autoRollbackOnFailure: true');
  });

  it('binds dispatch to the reviewed Python script and preserves failure routing', () => {
    const dispatchStart = source.indexOf(
      '} else if (runbookId === FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = source.slice(dispatchStart, dispatchStart + 1800);
    expect(dispatch).toContain("path.join('Scripts', 'rb_force_settlement_m365_deploy_001.py')");
    expect(dispatch).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dispatch).toContain('buildRunbookExecutionMessage(FORCE_SETTLEMENT_M365_DEPLOY_RUNBOOK_ID');
  });
});
