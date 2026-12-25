import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('KoreTradeX operational rollout registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const dockerfile = readFileSync(join(__dirname, '..', 'Dockerfile'), 'utf8');
  const script = readFileSync(
    join(__dirname, '..', '..', '..', 'Scripts', 'rb_koretradex_operational_rollout_001.py'),
    'utf8',
  );
  const runbookId = 'RB-KORETRADEX-OPERATIONAL-ROLLOUT-001';

  it('registers the immutable two-image customer-visible contract', () => {
    expect(source).toContain(`const KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID = '${runbookId}'`);
    const start = source.indexOf('runbookId: KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID');
    const registration = source.slice(start, start + 1800);
    expect(start).toBeGreaterThan(0);
    expect(registration).toContain("requiredParams: ['frontendImage', 'backendImage', 'identityClientId', 'executionIntentObject']");
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: true');
    expect(registration).toContain("implementationStatus: 'READY'");
  });

  it('packages and dispatches the rollback-capable handler', () => {
    expect(dockerfile).toContain('COPY Scripts/rb_koretradex_operational_rollout_001.py');
    const start = source.indexOf('} else if (runbookId === KORETRADEX_OPERATIONAL_ROLLOUT_RUNBOOK_ID)');
    const dispatch = source.slice(start, start + 1800);
    expect(dispatch).toContain("path.join('Scripts', 'rb_koretradex_operational_rollout_001.py')");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(script).toContain('KORETRADEX_REQUIRE_PERSISTENCE');
    expect(script).toContain('KORETRADEX_REQUIRE_EVENTBUS');
    expect(script).toContain('rollback_errors');
  });
});
