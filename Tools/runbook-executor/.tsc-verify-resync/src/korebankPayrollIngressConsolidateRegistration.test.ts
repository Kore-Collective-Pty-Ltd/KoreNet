import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(
    root,
    'config',
    'runbooks',
    'RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001.yaml',
  ),
  'utf8',
);

describe('KoreBank payroll ingress consolidation registration', () => {
  test('registers one gated exact-scope rollback-capable dispatcher', () => {
    expect(source).toContain("'RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001'");
    expect(source).toContain(
      'runbookId: KOREBANK_PAYROLL_INGRESS_CONSOLIDATE_RUNBOOK_ID',
    );
    expect(source).toContain(
      'runbookId === KOREBANK_PAYROLL_INGRESS_CONSOLIDATE_RUNBOOK_ID',
    );
    expect(source).toContain(
      "path.join('Scripts', 'rb_korebank_payroll_ingress_consolidate_001.py')",
    );
    expect(dockerfile).toContain(
      'COPY Scripts/rb_korebank_payroll_ingress_consolidate_001.py',
    );
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001.yaml',
    );
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('broadPruneAllowed: false');
    expect(spec).toContain('rollbackOnFailure: true');
  });
});
