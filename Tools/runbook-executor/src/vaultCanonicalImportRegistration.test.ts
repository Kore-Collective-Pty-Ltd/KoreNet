import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

describe('Canonical vault import registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const repoRoot = resolve(__dirname, '../../..');
  const dockerfile = readFileSync(
    join(repoRoot, 'Tools/runbook-executor/Dockerfile'),
    'utf8'
  );
  const spec = readFileSync(
    join(repoRoot, 'config/runbooks/RB-VAULT-CANONICAL-IMPORT-001.yaml'),
    'utf8'
  );

  it('registers and dispatches the governed zero-balance import', () => {
    expect(source).toContain(
      "const VAULT_CANONICAL_IMPORT_RUNBOOK_ID = 'RB-VAULT-CANONICAL-IMPORT-001'"
    );
    expect(source).toContain('runbookId: VAULT_CANONICAL_IMPORT_RUNBOOK_ID');
    expect(source).toContain(
      '} else if (runbookId === VAULT_CANONICAL_IMPORT_RUNBOOK_ID)'
    );
    expect(source).toContain("path.join(REPO_ROOT, 'Scripts', 'rb_vault_canonical_import_001.py')");
    expect(source).toContain(
      "publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'"
    );
  });

  it('declares the fail-closed non-money contract', () => {
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('createsNonZeroBalance: false');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('dryRunByDefault: false');
    expect(spec).toContain('amendedBy: owner-directive-2026-11-22');
    expect(spec).toContain('executablePosture: live-production');
    expect(spec).toContain('importedVaultLocked: true');
    expect(spec).toContain('unknownCurrency: XXX');
  });

  it('packages the exact script and contract', () => {
    expect(dockerfile).toContain('Scripts/rb_vault_canonical_import_001.py');
    expect(dockerfile).toContain('config/runbooks/RB-VAULT-CANONICAL-IMPORT-001.yaml');
  });
});
