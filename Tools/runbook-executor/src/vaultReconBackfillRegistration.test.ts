import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { SCRIPT_RUNBOOK_SCRIPTS } from './scriptRunbookRegistry';

describe('Vault reconciliation backfill registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const repoRoot = resolve(__dirname, '../../..');
  const dockerfile = readFileSync(join(repoRoot, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const spec = readFileSync(join(repoRoot, 'config/runbooks/RB-VAULT-RECON-BACKFILL-001.yaml'), 'utf8');
  const manifest = JSON.parse(
    readFileSync(join(repoRoot, 'config/vaults/vault-recon-backfill.v1.json'), 'utf8')
  ) as { runbookId: string; vaultsSha256: string; vaults: unknown[] };

  it('registers and dispatches the governed insert-only backfill', () => {
    expect(source).toContain("const VAULT_RECON_BACKFILL_RUNBOOK_ID = 'RB-VAULT-RECON-BACKFILL-001'");
    expect(source).toContain('runbookId: VAULT_RECON_BACKFILL_RUNBOOK_ID');
    expect(source).toContain('} else if (runbookId === VAULT_RECON_BACKFILL_RUNBOOK_ID)');
    expect(source).toContain("path.join(REPO_ROOT, 'Scripts', 'rb_vault_recon_backfill_001.py')");
    expect(SCRIPT_RUNBOOK_SCRIPTS['RB-VAULT-RECON-BACKFILL-001']).toBe('Scripts/rb_vault_recon_backfill_001.py');
  });

  it('declares the fail-closed non-money, insert-only contract', () => {
    for (const clause of [
      'movesMoney: false',
      'createsNonZeroBalance: false',
      'mutatesExistingVaults: false',
      'pnrPreflightRequired: true',
      'approvalEnvelopeRequired: true',
      'dryRunByDefault: false', 'amendedBy: owner-directive-2026-11-22', 'executablePosture: live-production',
      'initialBalance: 0',
    ]) {
      expect(spec).toContain(clause);
    }
  });

  it('packages the script, contract and a sealed manifest bound to this runbook', () => {
    expect(dockerfile).toContain('Scripts/rb_vault_recon_backfill_001.py');
    expect(dockerfile).toContain('config/runbooks/RB-VAULT-RECON-BACKFILL-001.yaml');
    expect(dockerfile).toMatch(/COPY config\/vaults\/\S+ \.\/config\/vaults\//);
    expect(manifest.runbookId).toBe('RB-VAULT-RECON-BACKFILL-001');
    expect(manifest.vaultsSha256).toMatch(/^[0-9a-f]{64}$/);
    expect(manifest.vaults.length).toBeGreaterThan(0);
  });
});
