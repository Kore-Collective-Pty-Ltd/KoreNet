import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import {
  korechainIngressHttpRepairRegistration,
  KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID,
  KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT,
} from './korechainIngressHttpRepairRegistration';

describe('korechain ingress HTTP repair registration', () => {
  it('is active, non-financial and gated', () => {
    expect(korechainIngressHttpRepairRegistration({})).toMatchObject({
      runbookId: KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID,
      registered: true,
      disabledForExecution: false,
      executable: true,
      executionPath: 'python-script',
      movesMoney: false,
      pnrPreflightRequired: true,
      approvalEnvelopeRequired: true,
      registrationStatus: 'ACTIVE',
      implementationStatus: 'READY',
    });
    expect(korechainIngressHttpRepairRegistration({
      RUNBOOK_DISABLE_KORECHAIN_INGRESS_HTTP_REPAIR: 'true',
    }).disabledForExecution).toBe(true);
  });

  it('has implementation, spec, registration and dispatch wiring', () => {
    const root = resolve(__dirname, '..', '..', '..');
    expect(existsSync(join(root, KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT))).toBe(true);
    const spec = readFileSync(join(root, 'config/runbooks/RB-KORECHAIN-INGRESS-HTTP-REPAIR-001.yaml'), 'utf8');
    expect(spec).toContain('runbookId: RB-KORECHAIN-INGRESS-HTTP-REPAIR-001');
    expect(spec).toContain('backendServicePortNumber: 8080');
    const index = readFileSync(join(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
    expect(index).toContain('...korechainIngressHttpRepairRegistration()');
    expect(index).toContain('runbookId === KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID');
  });
});
