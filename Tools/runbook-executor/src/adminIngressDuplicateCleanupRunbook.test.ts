import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(root, 'config', 'runbooks', 'RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001.yaml'),
  'utf8',
);

describe('admin ingress duplicate cleanup runbook registration', () => {
  test('registers, dispatches, audits failures, and packages both artifacts', () => {
    expect(source).toContain("'RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001'");
    expect(source).toContain('runbookId: ADMIN_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID');
    expect(source).toContain('runbookId === ADMIN_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_admin_ingress_duplicate_cleanup_001.py')");
    expect(source).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(dockerfile).toContain('COPY Scripts/rb_admin_ingress_duplicate_cleanup_001.py');
    expect(dockerfile).toContain('COPY config/runbooks/RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001.yaml');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('broadPruneAllowed: false');
  });
});
