import fs from 'node:fs';
import path from 'node:path';

describe('RB-SENTINEL-ARM-001 registration', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const spec = fs.readFileSync(
    path.resolve(__dirname, '../../../docs/runbooks/RB-SENTINEL-ARM-001.yaml'),
    'utf8'
  );

  it('catalogues the reviewed specification through the fail-closed pending registry', () => {
    expect(source).toContain(
      "['RB-SENTINEL-ARM-001', 'Sentinel Security Control Plane Arming', 'CRITICAL', 'docs/runbooks/RB-SENTINEL-ARM-001.yaml']"
    );
    expect(source).toMatch(/const PENDING_SPEC_RUNBOOKS[\s\S]*?disabledForExecution: true/);
    expect(source).toMatch(/const PENDING_SPEC_RUNBOOKS[\s\S]*?executable: false/);
    expect(source).toMatch(/const PENDING_SPEC_RUNBOOKS[\s\S]*?directExecutionSupported: false/);
  });

  it('keeps the arming contract propose-only and records the verified governance gates', () => {
    expect(spec).toMatch(/^proposeOnly: true$/m);
    expect(spec).toMatch(/^authoredInert: true$/m);
    expect(spec).toMatch(/^  armed: false$/m);
    expect(spec).toMatch(/^  quorumObtained: true$/m);
    expect(spec).toMatch(/^  shadowRehearsalAttested: true$/m);
    expect(spec).toMatch(/^  witnessDecisionObtained: true$/m);
    expect(spec).toMatch(/^  gateDecision: REFUSED$/m);
  });

  it('reports a runbook-specific execution-disabled error', () => {
    expect(source).toContain(
      '`[SECURITY] Runbook "${runbookId}" (${registration.title}) is registered but disabled for execution.`'
    );
    expect(source).not.toContain(
      "throw new Error('[SECURITY] Emergency Payroll runbook is ARMED-eligible but execution-disabled.')"
    );
  });
});