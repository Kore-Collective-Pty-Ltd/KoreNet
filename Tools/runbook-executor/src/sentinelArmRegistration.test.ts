import fs from 'node:fs';
import path from 'node:path';

describe('RB-SENTINEL-ARM-001 registration', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const spec = fs.readFileSync(
    path.resolve(__dirname, '../../../docs/runbooks/RB-SENTINEL-ARM-001.yaml'),
    'utf8'
  );

  it('catalogues the reviewed specification through the authored-inert registry', () => {
    const start = source.indexOf('const AUTHORED_INERT_SPEC_RUNBOOKS');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('];', start);
    const block = source.slice(start, end);
    expect(block).toContain("runbookId: 'RB-SENTINEL-ARM-001'");
    expect(block).toContain("'Sentinel Security Control Plane Arming'");
    expect(block).toContain("'docs/runbooks/RB-SENTINEL-ARM-001.yaml'");
    expect(block).toContain('disabledForExecution: true');
    expect(block).toContain('executable: false');
    expect(block).toContain('directExecutionSupported: false');
    expect(block).toContain("implementationStatus: 'AUTHORED_INERT'");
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
