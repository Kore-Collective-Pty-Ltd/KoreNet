import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('RB-CAPITEC-H2H-PAIN001-TEST-001 registration', () => {
  const runbookId = 'RB-CAPITEC-H2H-PAIN001-TEST-001';
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');

  const registration = (() => {
    const start = source.indexOf('runbookId: CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('\n  },', start);
    expect(end).toBeGreaterThan(start);
    return source.slice(start, end);
  })();

  it('is registered fail-closed with no direct execution support', () => {
    expect(registration).toContain('disabledForExecution: true');
    expect(registration).toContain('executable: false');
    expect(registration).toContain('directExecutionSupported: false');
    expect(registration).toContain('movesMoney: true');
    expect(registration).toContain("risk: 'CRITICAL'");
  });

  it('binds no dispatcher or execution path', () => {
    expect(source).not.toContain(`runbookId === '${runbookId}'`);
    expect(registration).not.toContain('executionPath:');
  });

  it('keeps the transaction specification blocked and Tier-2 gated', () => {
    const spec = readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'runbooks', 'rb-capitec-h2h-pain001-test-001.yaml'),
      'utf8'
    );
    expect(spec).toContain('implementationStatus: BLOCKED_PLACEHOLDER_CREDENTIALS_AND_NO_ENDPOINT');
    expect(spec).toContain('executable: false');
    expect(spec).toContain('directExecutionSupported: false');
    expect(spec).toContain('disabledByDefault: true');
    expect(spec).toContain('amount: "1000.00"');
    expect(spec).toContain('A test payment is still a payment.');
  });
});
