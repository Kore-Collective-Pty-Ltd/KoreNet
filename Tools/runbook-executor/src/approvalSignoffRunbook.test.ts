import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

describe('RB-APPROVAL-SIGNOFF-001 governance spine registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const registry = readFileSync(join(__dirname, 'scriptRunbookRegistry.ts'), 'utf8');
  const runbookId = 'RB-APPROVAL-SIGNOFF-001';

  // Owner directive 2026-11-30 promoted the spine from authored-inert to
  // executable posture: a fail-closed verifier handler verifies every
  // approvalChain gate at runtime and appends a SPINE_VERIFIED evidence
  // record. The handler approves and signs nothing — approval remains
  // human-operated; its gates are unchanged.

  it('is no longer inside AUTHORED_INERT_SPEC_RUNBOOKS', () => {
    const start = source.indexOf('const AUTHORED_INERT_SPEC_RUNBOOKS: RunbookRegistration[] = [');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('];', start);
    expect(end).toBeGreaterThan(start);
    expect(source.slice(start, end)).not.toContain(`runbookId: '${runbookId}'`);
  });

  it('is bound to a real handler in SCRIPT_RUNBOOK_SCRIPTS', () => {
    expect(registry).toContain(`'${runbookId}': 'Scripts/rb_approval_signoff_001.py'`);
    expect(
      existsSync(join(__dirname, '..', '..', '..', 'Scripts', 'rb_approval_signoff_001.py'))
    ).toBe(true);
  });

  it('is listed executable in PROMOTED_SPEC_RUNBOOKS', () => {
    const start = source.indexOf('const PROMOTED_SPEC_RUNBOOKS');
    const end = source.indexOf('];', start);
    const block = source.slice(start, end);
    expect(block).toContain(`runbookId: '${runbookId}'`);
    expect(block).toContain("executionPath: 'python-script'");
    expect(block).toContain("implementationStatus: 'READY'");
  });

  it('handler enforces every approvalChain gate and signs nothing', () => {
    const handler = readFileSync(
      join(__dirname, '..', '..', '..', 'Scripts', 'rb_approval_signoff_001.py'),
      'utf8'
    );
    for (const gate of [
      'witness-roles', 'sovereign-quorum', 'shadow-rehearsal-attestation',
      'rs256-approval-envelope', 'pnr-preflight', 'kill-switch',
      'confirmation-phrase', 'executor-dispatch',
    ]) {
      expect(handler).toContain(gate);
    }
    expect(handler).toContain('SPINE_VERIFIED');
    expect(handler).toContain('human-operated');
    expect(handler).not.toContain('self_approve');
  });

  it('keeps the spec consistent with executable posture', () => {
    const spec = readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'runbooks', `${runbookId}.yaml`),
      'utf8'
    );
    expect(spec).toContain('status: ACTIVE');
    expect(spec).toContain('proposeOnly: false');
    expect(spec).toContain('authoredInert: false');
    expect(spec).toContain('agentMayNotSign: true');
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('dispatcherBound: true');
    expect(spec).toContain('executionPath: python-script');
    expect(spec).toContain('scriptPath: Scripts/rb_approval_signoff_001.py');
  });
});
