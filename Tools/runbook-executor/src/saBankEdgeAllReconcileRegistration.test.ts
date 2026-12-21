import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

describe('all-bank SA edge reconcile registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
  const repoRoot = resolve(__dirname, '../../..');
  const manifest = readFileSync(
    join(repoRoot, 'Tools/runbook-executor/runtime-payload-manifest.txt'),
    'utf8'
  );
  const spec = readFileSync(
    join(repoRoot, 'config/runbooks/RB-SA-BANK-EDGE-ALL-RECONCILE-001.yaml'),
    'utf8'
  );
  const runbookId = 'RB-SA-BANK-EDGE-ALL-RECONCILE-001';

  it('registers the complete fail-closed metadata contract', () => {
    expect(source).toContain(`'${runbookId}'`);
    expect(source).toContain(
      "parseBooleanEnv(\n      'RUNBOOK_DISABLE_SA_BANK_EDGE_ALL_RECONCILE'"
    );

    const detailsStart = source.indexOf(
      "scriptPath: 'Scripts/rb_sa_bank_edge_all_reconcile_001.py'"
    );
    expect(detailsStart).toBeGreaterThan(0);
    const details = source.slice(detailsStart, detailsStart + 1800);
    expect(details).toContain('movesMoney: false');
    expect(details).toContain('setsCustomerVisible: false');
    expect(details).toContain('idempotent: true');
    expect(details).toContain('shadowModeOnly: true');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain("risk: 'HIGH'");
    expect(details).toContain("'bindings'");
    expect(details).toContain("'executionIntentObject'");
    expect(spec).toContain('status: ACTIVE');
    expect(spec).toContain('zeroReplicasAccepted: false');
    expect(spec).toContain('zeroEndpointsAccepted: false');
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('submitsBankInstructions: false');
  });

  it('binds dispatch to the governed adapter and preserves failure routing', () => {
    const dispatchStart = source.indexOf(
      '} else if (runbookId === SA_BANK_EDGE_ALL_RECONCILE_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = source.slice(dispatchStart, dispatchStart + 1800);
    expect(dispatch).toContain('await dispatchSimplePythonRunbookAsync(');
    expect(dispatch).toContain(
      "path.join('Scripts', 'rb_sa_bank_edge_all_reconcile_001.py')"
    );
    expect(dispatch).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dispatch).toContain(
      'buildRunbookExecutionMessage(SA_BANK_EDGE_ALL_RECONCILE_RUNBOOK_ID'
    );
  });

  it('packages the adapter, helper, spec, chart payloads, and all 21 bank profiles', () => {
    expect(manifest).toContain(
      'Scripts/rb_sa_bank_edge_all_reconcile_001.py|Scripts/rb_sa_bank_edge_all_reconcile_001.py'
    );
    expect(manifest).toContain(
      'Scripts/deploy_sa_bank_edge_stacks.py|Scripts/deploy_sa_bank_edge_stacks.py'
    );
    expect(manifest).toContain(
      'config/runbooks/RB-SA-BANK-EDGE-ALL-RECONCILE-001.yaml|config/runbooks/RB-SA-BANK-EDGE-ALL-RECONCILE-001.yaml'
    );
    for (const bank of [
      'absa',
      'african-bank',
      'bidvest',
      'capitec',
      'discovery',
      'eml-mutual',
      'fnb',
      'grindrod',
      'investec',
      'ithala',
      'mercantile',
      'nedbank',
      'postbank',
      'sarb',
      'sasfin',
      'standard_bank',
      'standardchartered',
      'stanlib',
      'tymebank',
      'ubank',
      'zerobank',
    ]) {
      expect(manifest).toContain(
        `Infrastructure/edge-nodes/configs/${bank}.yaml|Infrastructure/edge-nodes/configs/${bank}.yaml`
      );
    }
    expect(manifest).toContain(
      'Infrastructure/edge-nodes/helm/korenet-edge/values.schema.json|Infrastructure/edge-nodes/helm/korenet-edge/values.schema.json'
    );
  });

  it('registers the script path in the script runbook registry', () => {
    const registry = readFileSync(
      join(__dirname, 'scriptRunbookRegistry.ts'),
      'utf8'
    );
    expect(registry).toContain(
      `'${runbookId}': 'Scripts/rb_sa_bank_edge_all_reconcile_001.py'`
    );
  });
});
