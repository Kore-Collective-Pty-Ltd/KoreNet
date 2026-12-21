import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

describe('ABN AMRO Account Information rollout registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
  const repoRoot = resolve(__dirname, '../../..');
  const dockerfile = readFileSync(
    join(repoRoot, 'Tools/runbook-executor/Dockerfile'),
    'utf8'
  );
  const spec = readFileSync(
    join(
      repoRoot,
      'config/runbooks/RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml'
    ),
    'utf8'
  );
  const runbookId = 'RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001';

  it('registers a fixed-scope high-risk governed rollout', () => {
    const registrationStart = source.indexOf(
      'runbookId: ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID'
    );
    expect(registrationStart).toBeGreaterThan(0);
    const registration = source.slice(registrationStart, registrationStart + 1800);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain("executionPath: 'python-script'");
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: true');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain("'sourceCommit'");
    expect(registration).toContain("'manifestSha256'");
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");

    expect(spec).toContain(`runbookId: ${runbookId}`);
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('dryRunByDefault: false');
    expect(spec).toContain('amendedBy: owner-directive-2026-11-22');
    expect(spec).toContain('executablePosture: live-production');
    expect(spec).toContain('immutableImageRequired: true');
    expect(spec).toContain('rollbackOnFailure: true');
    expect(spec).toContain('deployment/korenet-api-abnamro image only');
    expect(spec).toContain('ingress/abnamro-tenant');
  });

  it('dispatches only the reviewed script and routes failures', () => {
    const dispatchStart = source.indexOf(
      '} else if (runbookId === ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = source.slice(dispatchStart, dispatchStart + 1800);
    expect(dispatch).toContain(
      "path.join('Scripts', 'rb_abnamro_account_information_rollout_001.py')"
    );
    expect(dispatch).toContain(
      "publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'"
    );
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dispatch).toContain(
      'buildRunbookExecutionMessage(\n          ABNAMRO_ACCOUNT_INFORMATION_ROLLOUT_RUNBOOK_ID'
    );
  });

  it('packages the exact script, spec and canonical manifest', () => {
    expect(dockerfile).toContain(
      'COPY Scripts/rb_abnamro_account_information_rollout_001.py'
    );
    expect(dockerfile).toContain(
      'COPY Infrastructure/k8s/abnamro-credentials-page.yaml'
    );
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml'
    );
  });
});