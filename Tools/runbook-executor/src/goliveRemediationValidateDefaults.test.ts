import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * Regression guard for RB-GOLIVE-REMEDIATION-VALIDATE-001 endpoint defaults.
 *
 * The Python handler deliberately prefers explicit runbook parameters over pod
 * environment. These assertions pin the executor-owned default parameter contract
 * and the subprocess merge so a plain signed invocation cannot silently revert to
 * mutable/stale KORENET_API_BASE or PNR_PREFLIGHT_URL environment wiring.
 */
describe('go-live remediation validator default parameters', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const apiBase = 'http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000';
  const pnrBase = 'http://koreops-pnr.korenet.svc.cluster.local:8080';

  it('declares the fixed cluster-local default parameter values', () => {
    const start = source.indexOf('const GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS');
    expect(start).toBeGreaterThan(0);
    const declaration = source.slice(start, start + 700);

    expect(declaration).toContain(`apiBase: '${apiBase}'`);
    expect(declaration).toContain(`pnrBase: '${pnrBase}'`);
  });

  it('publishes the defaults in the executable runbook registration metadata', () => {
    const scriptStart = source.indexOf("scriptPath: 'Scripts/rb_golive_remediation_validate_001.py'");
    expect(scriptStart).toBeGreaterThan(0);
    const start = source.lastIndexOf('runbookId: GOLIVE_REMEDIATION_VALIDATE_RUNBOOK_ID,', scriptStart);
    expect(start).toBeGreaterThan(0);
    const registration = source.slice(start, start + 1200);

    expect(registration).toContain('defaultParams: GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS');
    expect(registration).toContain("'pnrBase'");
    expect(registration).toContain("'pnrToken'");
    expect(registration).toContain("'window'");
  });

  it('merges defaults only into the subprocess payload with caller values taking precedence', () => {
    const start = source.indexOf('function dispatchGoliveRemediationValidateRunbook');
    expect(start).toBeGreaterThan(0);
    const dispatch = source.slice(start, start + 1800);

    expect(dispatch).toContain('const subprocessParameters = {');
    expect(dispatch).toContain('...GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS,');
    expect(dispatch).toContain('...parameters,');
    expect(dispatch).toContain('KORENET_RUNBOOK_PARAMETERS: JSON.stringify(subprocessParameters)');
    expect(dispatch.indexOf('...GOLIVE_REMEDIATION_VALIDATE_DEFAULT_PARAMS,')).toBeLessThan(
      dispatch.indexOf('...parameters,')
    );
  });
});
