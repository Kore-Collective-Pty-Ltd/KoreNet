import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('RB-APPROVAL-SIGNOFF-001 governance spine registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const runbookId = 'RB-APPROVAL-SIGNOFF-001';

  const pendingSpecArray = (() => {
    const start = source.indexOf('const PENDING_SPEC_RUNBOOKS: RunbookRegistration[] = [');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('].map(([runbookId, title, risk, specPath])', start);
    expect(end).toBeGreaterThan(start);
    return source.slice(start, end);
  })();

  it('is registered registration-only inside PENDING_SPEC_RUNBOOKS', () => {
    expect(pendingSpecArray).toContain(
      `['${runbookId}', 'Approval and Sign-off Governance Spine', 'HIGH', 'config/runbooks/${runbookId}.yaml']`
    );
  });

  it('inherits the fail-closed mapping that disables execution', () => {
    const mapStart = source.indexOf('].map(([runbookId, title, risk, specPath])');
    const mapping = source.slice(mapStart, mapStart + 1200);
    expect(mapping).toContain('disabledForExecution: true');
    expect(mapping).toContain('executable: false');
    expect(mapping).toContain('directExecutionSupported: false');
    expect(mapping).toContain('eligibleOnlyAfterArming: true');
    expect(mapping).toContain("implementationStatus: 'PENDING'");
  });

  // The spine defines the approval chain; binding a dispatcher would make the
  // gate definition itself executable.
  it('binds no dispatcher and no execution path', () => {
    expect(source).not.toContain('APPROVAL_SIGNOFF_RUNBOOK_ID');
    expect(source).not.toContain(`runbookId === '${runbookId}'`);
    expect(source).not.toContain(`RUNBOOK_DISABLE_APPROVAL_SIGNOFF`);
  });

  it('keeps the spec authored inert', () => {
    const spec = readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'runbooks', `${runbookId}.yaml`),
      'utf8'
    );
    expect(spec).toContain('status: PENDING_IMPLEMENTATION');
    expect(spec).toContain('proposeOnly: true');
    expect(spec).toContain('authoredInert: true');
    expect(spec).toContain('agentMayNotSign: true');
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('agentMayExecute: false');
    expect(spec).toContain('agentMayApprove: false');
    expect(spec).toContain('selfApprovalAllowed: false');
    expect(spec).toContain('dispatcherBound: false');
    expect(spec).toContain('executionPath: none');
  });
});
