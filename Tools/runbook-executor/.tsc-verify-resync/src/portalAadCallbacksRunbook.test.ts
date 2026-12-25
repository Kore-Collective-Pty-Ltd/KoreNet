import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('portal Entra callbacks runbook registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const script = readFileSync(
    join(__dirname, '..', '..', '..', 'Scripts', 'rb_portal_aad_callbacks_001.py'),
    'utf8'
  );
  const runbookId = 'RB-PORTAL-AAD-CALLBACKS-001';
  const onboardingCallback = 'https://onboarddashboard.korenet.cloud/auth/callback';

  it('registers the exact executable fail-closed contract', () => {
    expect(source).toContain(`const PORTAL_AAD_CALLBACKS_RUNBOOK_ID = '${runbookId}'`);
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_PORTAL_AAD_CALLBACKS', false)");
    const start = source.indexOf("scriptPath: 'Scripts/rb_portal_aad_callbacks_001.py'");
    const details = source.slice(start, start + 1400);
    expect(start).toBeGreaterThan(0);
    expect(details).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${runbookId}'`);
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain('autoRollbackOnFailure: true');
  });

  it('binds dispatch and locks the exact app and callbacks', () => {
    const start = source.indexOf('} else if (runbookId === PORTAL_AAD_CALLBACKS_RUNBOOK_ID)');
    const dispatch = source.slice(start, start + 1600);
    expect(start).toBeGreaterThan(0);
    expect(dispatch).toContain("path.join('Scripts', 'rb_portal_aad_callbacks_001.py')");
    expect(script).toContain(onboardingCallback);
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(script).toContain('APP_ID = "806affba-91cf-427b-b5bd-2442e24b4961"');
    expect(script).toContain('"https://kcm1.korenet.cloud/auth/callback"');
    expect(script).toContain('"https://unify.korenet.cloud/auth/callback"');
    expect(script).toContain('"https://approvals.korenet.cloud/auth/callback"');
    expect(script).toContain('"https://control.korenet.cloud/auth/callback"');
    expect(script).toContain('"https://controlcenter.korenet.cloud/auth/callback"');
    expect(script).toContain('"https://trading.korenet.cloud/auth/callback"');
  });

  it('packages and dispatches the exact crypto browser rollout through existing gates', () => {
    const root = join(__dirname, '..', '..', '..');
    const dockerfile = readFileSync(join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const spec = readFileSync(join(root, 'config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml'), 'utf8');
    expect(source).toContain("const CRYPTO_BROWSER_ROLLOUT_RUNBOOK_ID = 'RB-CRYPTO-BROWSER-ROLLOUT-001'");
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_CRYPTO_BROWSER_ROLLOUT', false)");
    const start = source.indexOf('} else if (runbookId === CRYPTO_BROWSER_ROLLOUT_RUNBOOK_ID)');
    expect(start).toBeGreaterThan(0);
    const dispatch = source.slice(start, start + 1600);
    expect(dispatch).toContain("path.join('Scripts', 'rb_crypto_browser_rollout_001.py')");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dockerfile).toContain('COPY Scripts/rb_crypto_browser_rollout_001.py');
    expect(dockerfile).toContain('COPY config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('CONFIRM RUNBOOK EXECUTION: RB-CRYPTO-BROWSER-ROLLOUT-001');
  });
});
