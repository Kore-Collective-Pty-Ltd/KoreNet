import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('RB-APPROVAL-SIGNOFF-001 governance spine registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const runbookId = 'RB-APPROVAL-SIGNOFF-001';

  const inertSpecArray = (() => {
    const start = source.indexOf('const AUTHORED_INERT_SPEC_RUNBOOKS: RunbookRegistration[] = [');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('];', start);
    expect(end).toBeGreaterThan(start);
    return source.slice(start, end);
  })();

  it('is registered authored-inert inside AUTHORED_INERT_SPEC_RUNBOOKS', () => {
    expect(inertSpecArray).toContain(`runbookId: '${runbookId}'`);
    expect(inertSpecArray).toContain('Approval and Sign-off Governance Spine');
    expect(inertSpecArray).toContain(`specPath: 'config/runbooks/${runbookId}.yaml'`);
  });

  it('is registered permanently non-executable', () => {
    const entry = inertSpecArray.slice(inertSpecArray.indexOf(`runbookId: '${runbookId}'`));
    const block = entry.slice(0, 2_000);
    expect(block).toContain('disabledForExecution: true');
    expect(block).toContain('executable: false');
    expect(block).toContain('directExecutionSupported: false');
    expect(block).toContain('eligibleOnlyAfterArming: true');
    expect(block).toContain("implementationStatus: 'AUTHORED_INERT'");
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
