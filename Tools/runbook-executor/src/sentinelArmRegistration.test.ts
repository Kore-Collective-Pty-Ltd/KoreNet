import fs from 'node:fs';
import path from 'node:path';

describe('RB-SENTINEL-ARM-001 registration', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const spec = fs.readFileSync(
    path.resolve(__dirname, '../../../docs/runbooks/RB-SENTINEL-ARM-001.yaml'),
    'utf8'
  );

  it('catalogues the promoted executable registration with its arming gates intact', () => {
    // Promoted from authored-inert to executable-eligible by owner directive
    // 2026-11-30; the registration must still be disabled-by-default,
    // arming-gated and never directly executable.
    const start = source.indexOf("runbookId: 'RB-SENTINEL-ARM-001'");
    expect(start).toBeGreaterThan(0);
    const block = source.slice(start, source.indexOf('note:', start));
    expect(block).toContain("'Sentinel Security Control Plane Arming'");
    expect(block).toContain("'docs/runbooks/RB-SENTINEL-ARM-001.yaml'");
    expect(block).toContain("disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SENTINEL_ARM', true)");
    expect(block).toContain('eligibleOnlyAfterArming: true');
    expect(block).toContain('executionIntentRequired: true');
    expect(block).toContain("executionPath: 'python-script'");
    expect(block).toContain("scriptPath: 'Scripts/rb_sentinel_arm_001.py'");
    expect(block).toContain('directExecutionSupported: false');
    expect(block).toContain('pnrPreflightRequired: true');
    expect(block).toContain('approvalEnvelopeRequired: true');
    expect(block).toContain("implementationStatus: 'READY'");
  });

  it('records the owner-directive promotion and keeps every verified governance gate', () => {
    expect(spec).toMatch(/^status: EXECUTABLE$/m);
    expect(spec).toMatch(/^amendedBy: owner-directive-2026-11-30/m);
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
