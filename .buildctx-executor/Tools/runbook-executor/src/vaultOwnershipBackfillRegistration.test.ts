import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

describe('Vault ownership backfill registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const repoRoot = resolve(__dirname, '../../..');
  const dockerfile = readFileSync(
    join(repoRoot, 'Tools/runbook-executor/Dockerfile'),
    'utf8'
  );
  const spec = readFileSync(
    join(repoRoot, 'config/runbooks/RB-VAULT-OWNERSHIP-BACKFILL-001.yaml'),
    'utf8'
  );
  const runbookId = 'RB-VAULT-OWNERSHIP-BACKFILL-001';

  it('registers a high-risk governed backfill that cannot move money', () => {
    const start = source.indexOf('runbookId: VAULT_OWNERSHIP_BACKFILL_RUNBOOK_ID');
    expect(start).toBeGreaterThan(0);
    const registration = source.slice(start, start + 2400);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain("executionPath: 'python-script'");
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: false');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain("'mappingWorkbookSha256'");
    expect(registration).toContain("'evidenceManifestSha256'");
    expect(registration).toContain("'includeSlugResolution'");
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
  });

  it('is disabled for execution until both schema migrations are applied', () => {
    const start = source.indexOf('runbookId: VAULT_OWNERSHIP_BACKFILL_RUNBOOK_ID');
    const registration = source.slice(start, start + 2400);
    expect(registration).toContain(
      "parseBooleanEnv('RUNBOOK_DISABLE_VAULT_OWNERSHIP_BACKFILL', true)"
    );
    expect(registration).toContain("implementationStatus: 'PENDING'");
    expect(registration).toContain('20260813000001_AddVaultOwnershipStructure');
    expect(registration).toContain('20260814000001_AddVaultOwnershipSnapshots');
  });

  it('declares the ownership columns writable and the money columns guarded', () => {
    expect(spec).toContain(`runbookId: ${runbookId}`);
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('mutatesBalance: false');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('dryRunByDefault: true');
    expect(spec).toContain('rollbackOnFailure: true');
    expect(spec).toContain('evidenceRefRequired: true');
    expect(spec).toContain('slugResolutionRequiresExplicitOptIn: true');

    for (const column of [
      'Vaults.Balance',
      'Vaults.Currency',
      'Vaults.IsLocked',
      'Vaults.AuthorizedSigners',
      'Vaults.MultiSigThreshold',
      'Vaults.WeeklyLimit',
      'Vaults.DailyLimit',
      'Vaults.PerTxLimit',
    ]) {
      expect(spec).toContain(column);
    }
  });

  it('records the registered entities and the blockers that gate reliance', () => {
    expect(spec).toContain('Kore Collective Pty Ltd');
    expect(spec).toContain('2020/118214/07');
    expect(spec).toContain('The 4one7 Movement');
    expect(spec).toContain('228-159 NPO');
    expect(spec).toContain('registryBacked: false');
    expect(spec).toContain('INVESTEC-REGISTRATION-CONFLICT');
    expect(spec).toContain('KYC-PENDING-JOINT-HOLDER');
    expect(spec).toContain('VZ-CUSTODY-AGREEMENT-ABSENT');
  });

  it('dispatches only the reviewed script and routes failures to the bus', () => {
    const start = source.indexOf(
      '} else if (runbookId === VAULT_OWNERSHIP_BACKFILL_RUNBOOK_ID)'
    );
    expect(start).toBeGreaterThan(0);
    const dispatch = source.slice(start, start + 1800);
    expect(dispatch).toContain(
      "path.join('Scripts', 'rb_vault_ownership_backfill_001.py')"
    );
    expect(dispatch).toContain(
      "publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'"
    );
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dispatch).toContain('rolled back');
  });

  it('packages the exact script and spec into the image', () => {
    expect(dockerfile).toContain(
      'COPY Scripts/rb_vault_ownership_backfill_001.py'
    );
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-VAULT-OWNERSHIP-BACKFILL-001.yaml'
    );
  });
});
