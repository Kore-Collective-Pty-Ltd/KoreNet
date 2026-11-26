import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(root, 'config', 'runbooks', 'RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001.yaml'),
  'utf8',
);

describe('verification ingress duplicate cleanup registration', () => {
  test('registers, dispatches, audits failures, and packages fixed-target artifacts', () => {
    expect(source).toContain("'RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001'");
    expect(source).toContain('runbookId: VERIFY_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID');
    expect(source).toContain('runbookId === VERIFY_INGRESS_DUPLICATE_CLEANUP_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_verify_ingress_duplicate_cleanup_001.py')");
    expect(source).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(dockerfile).toContain('COPY Scripts/rb_verify_ingress_duplicate_cleanup_001.py');
    expect(dockerfile).toContain('COPY config/runbooks/RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001.yaml');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('broadPruneAllowed: false');
    expect(spec).toContain('name: verify-module-verify');
    expect(spec).toContain('name: fleet-portals-canonical');
  });
});
