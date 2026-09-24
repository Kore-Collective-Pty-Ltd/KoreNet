import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('RB-KORETRADEX-INGRESS-RECONCILE-001 registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const runbookId = 'RB-KORETRADEX-INGRESS-RECONCILE-001';
  const repoRoot = join(__dirname, '..', '..', '..');

  const spec = readFileSync(
    join(repoRoot, 'config', 'runbooks', `${runbookId}.yaml`),
    'utf8'
  );
  const script = readFileSync(
    join(repoRoot, 'Scripts', 'rb_koretradex_ingress_reconcile_001.py'),
    'utf8'
  );

  it('is registered executable and bound to its script', () => {
    expect(source).toContain(`const KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID = '${runbookId}'`);
    expect(source).toContain("scriptPath: 'Scripts/rb_koretradex_ingress_reconcile_001.py'");
    expect(source).toContain("executionPath: 'python-script'");
    expect(source).toContain("specPath: 'config/runbooks/RB-KORETRADEX-INGRESS-RECONCILE-001.yaml'");
  });

  it('is no longer carried in the pending-spec registry', () => {
    const start = source.indexOf('const PENDING_SPEC_RUNBOOKS: RunbookRegistration[] = [');
    const end = source.indexOf('].map(([runbookId, title, risk, specPath])', start);
    expect(source.slice(start, end)).not.toContain(runbookId);
  });

  it('dispatches through the governed python dispatcher', () => {
    expect(source).toContain('runbookId === KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_koretradex_ingress_reconcile_001.py')");
  });

  it('can be disabled by environment without a code change', () => {
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_KORETRADEX_INGRESS_RECONCILE', true)");
  });

  it('declares the cutover as customer-visible and not money-moving', () => {
    const start = source.indexOf('runbookId: KORETRADEX_INGRESS_RECONCILE_RUNBOOK_ID');
    const registration = source.slice(start, start + 1400);
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: true');
    expect(registration).toContain("risk: 'HIGH'");
  });

  it('pins execution to the reviewed spec and declared ingress', () => {
    expect(source).toContain("requiredParams: ['specSha256', 'declaredIngressSha256', 'retireIngresses', 'verificationOnly']");
    expect(script).toContain('Runbook spec SHA-256 mismatch');
    expect(script).toContain('Declared ingress SHA-256 mismatch');
  });

  it('bounds deletion to the single target after GitOps retirement', () => {
    expect(script).toContain('RETIRABLE: tuple[tuple[str, str], ...] = (("default", "korenet-koretradex"),)');
    expect(script).toContain('GitOps retirement prerequisite incomplete');
    expect(script).toContain('is not retirable by this runbook');
    expect(spec).toContain('status: BLOCKED_PENDING_GITOPS_RETIREMENT');
  });

  it('refuses to retire the declared console ingress', () => {
    expect(script).toContain('KEEP = ("default", "koretradex")');
    expect(script).toContain('Refusing to retire the declared console ingress');
  });

  it('refuses any target claiming the Trading domain', () => {
    expect(script).toContain('PROTECTED_HOSTS = ("trading.korenet.cloud",)');
    expect(script).toContain('claims protected host');
  });

  it('dry-runs every delete and restores on verification failure', () => {
    expect(script).toContain('--dry-run=server');
    expect(script).toContain('def restore_all(');
    expect(script).toContain('restore_all(rollback, correlation_id, repo_root)');
  });

  it('records the owner decision that keeps the declared console ingress', () => {
    expect(spec).toContain('selectedOption: B');
    expect(spec).toContain('ingress: default/koretradex');
    expect(spec).toContain('source: clients/kcm1-trading/ingress.yaml');
  });

  it('holds the Trading domain out of scope in the spec', () => {
    expect(spec).toContain('host: trading.korenet.cloud');
    expect(spec).toContain('this runbook must not alter the Trading domain');
  });

  it('declares the cutover as user-visible rather than a no-op', () => {
    expect(spec).toContain('userVisibleCutover: true');
    expect(spec).toContain('dryRunFirst: required');
  });
});
