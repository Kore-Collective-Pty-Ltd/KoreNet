import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('Prologis tenant provisioning runbook registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const dockerfile = readFileSync(join(__dirname, '..', 'Dockerfile'), 'utf8');
  const secretProviderClass = readFileSync(
    join(__dirname, '..', '..', '..', 'deploy', 'k8s', 'mcp-runbook-executor', 'secretproviderclass.yaml'),
    'utf8'
  );
  const script = readFileSync(
    join(__dirname, '..', '..', '..', 'Scripts', 'rb_prologis_tenant_provision_001.py'),
    'utf8'
  );
  const runbookId = 'RB-PROLOGIS-TENANT-PROVISION-001';

  it('registers the exact executable fail-closed contract', () => {
    expect(source).toContain(`const PROLOGIS_TENANT_PROVISION_RUNBOOK_ID = '${runbookId}'`);
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_PROLOGIS_TENANT_PROVISION', false)");
    const start = source.indexOf("scriptPath: 'Scripts/rb_prologis_tenant_provision_001.py'");
    const details = source.slice(start, start + 1500);
    expect(start).toBeGreaterThan(0);
    expect(details).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${runbookId}'`);
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain('idempotent: true');
    expect(details).toContain('movesMoney: false');
  });

  it('binds dispatch, packages the script, and locks the requested tenant identity', () => {
    const start = source.indexOf('} else if (runbookId === PROLOGIS_TENANT_PROVISION_RUNBOOK_ID)');
    const dispatch = source.slice(start, start + 1500);
    expect(start).toBeGreaterThan(0);
    expect(dispatch).toContain("path.join('Scripts', 'rb_prologis_tenant_provision_001.py')");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dockerfile).toContain(
      'COPY Scripts/rb_prologis_tenant_provision_001.py ./Scripts/rb_prologis_tenant_provision_001.py'
    );
    expect(script).toContain('APPLICATION_ID = "TENANT-PROLOGIS"');
    expect(script).toContain('INSTITUTION_NAME = "Prologis"');
    expect(script).toContain('BANK_SLUG = "prologis"');
    expect(script).toContain('OPERATOR_EMAIL = "shaun@korenet.cloud"');
    expect(script).toContain('KORENET_TENANT_PROVISIONING_SIGNING_KEY_FILE');
    expect(script).toContain('JWT_TTL_SECONDS = 5 * 60');
    expect(secretProviderClass).toContain('objectName: RUNBOOK-EXECUTOR-API-JWT-SIGNING-KEY');
    expect(secretProviderClass).toContain('objectAlias: KORENET_TENANT_PROVISIONING_SIGNING_KEY');
    expect(script).not.toContain('KORENET_TENANT_PROVISIONING_TOKEN');
  });
});
