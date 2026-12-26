import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('KCM host-swap runbook registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const script = readFileSync(
    join(__dirname, '..', '..', '..', 'Scripts', 'rb_kcm_host_swap_001.py'),
    'utf8'
  );
  const runbookId = 'RB-KCM-HOST-SWAP-001';

  it('registers the executable fail-closed contract', () => {
    expect(source).toContain(`const KCM_HOST_SWAP_RUNBOOK_ID = '${runbookId}'`);
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_KCM_HOST_SWAP', false)");

    const detailsStart = source.indexOf("scriptPath: 'Scripts/rb_kcm_host_swap_001.py'");
    expect(detailsStart).toBeGreaterThan(0);
    const details = source.slice(detailsStart, detailsStart + 1300);
    expect(details).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${runbookId}'`);
    expect(details).toContain('setsCustomerVisible: true');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain('autoRollbackOnFailure: true');
  });

  it('binds dispatch to the reviewed handler and failure topic', () => {
    const dispatchStart = source.indexOf('} else if (runbookId === KCM_HOST_SWAP_RUNBOOK_ID)');
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = source.slice(dispatchStart, dispatchStart + 1700);
    expect(dispatch).toContain("path.join('Scripts', 'rb_kcm_host_swap_001.py')");
    expect(dispatch).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
  });

  it('locks the exact routes and rollback order in the handler', () => {
    expect(script).toContain('"crm.korenet.cloud": ("crm-portal", 8080)');
    expect(script).toContain('"kcm2.korenet.cloud": ("cardportal", 8080)');
    expect(script).not.toContain('"kcm1.korenet.cloud": ("crm-portal", 8080)');
    expect(script).not.toContain('"kcm1.1.korenet.cloud":');
    expect(script).toContain('for ingress_name in (CRM_INGRESS, CARD_INGRESS)');
  });
});
