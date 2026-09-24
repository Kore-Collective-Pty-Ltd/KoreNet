import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

describe('seven-bank shadow observer rollout registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const repoRoot = resolve(__dirname, '../../..');
  const dockerfile = readFileSync(join(repoRoot, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const spec = readFileSync(
    join(repoRoot, 'config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml'),
    'utf8'
  );
  const runbookId = 'RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001';
  const postgresRunbookId = 'RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001';
  const postgresInfraRunbookId = 'RB-SA-BANK-EDGE-POSTGRES-INFRA-001';
  const imagesBuildRunbookId = 'RB-SA-BANK-EDGE-IMAGES-BUILD-001';

  it('registers the complete fail-closed metadata contract', () => {
    expect(source).toContain(`'${runbookId}'`);
    expect(source).toContain("parseBooleanEnv(\n      'RUNBOOK_DISABLE_SA_BANK_EDGE_OBSERVERS_ROLLOUT'");

    const detailsStart = source.indexOf(
      "scriptPath: 'Scripts/rb_sa_bank_edge_observers_rollout_001.py'"
    );
    expect(detailsStart).toBeGreaterThan(0);
    const details = source.slice(detailsStart, detailsStart + 1800);
    expect(details).toContain('movesMoney: false');
    expect(details).toContain('setsCustomerVisible: false');
    expect(details).toContain('idempotent: true');
    expect(details).toContain('shadowModeOnly: true');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain('autoRollbackOnFailure: true');
    expect(details).toContain('minimumReplicasPerBank: 2');
    expect(details).toContain('workloadsPerBank: 3');
    expect(details).toContain("risk: 'HIGH'");
    expect(details).toContain("'bankServerImage'");
    expect(details).toContain("'gatewayImage'");
    expect(details).toContain("'serviceBusNamespaceFqdn'");
    expect(details).toContain("'dnsZoneResourceId'");
    expect(spec).toContain('status: ACTIVE');
    expect(spec).toContain('zeroReplicasAccepted: false');
    expect(spec).toContain('zeroEndpointsAccepted: false');
  });

  it('registers and packages the governed immutable image builder', () => {
    expect(source).toContain(`'${imagesBuildRunbookId}'`);
    const detailsStart = source.indexOf(
      "scriptPath: 'Scripts/rb_sa_bank_edge_images_build_001.py'"
    );
    expect(detailsStart).toBeGreaterThan(0);
    const details = source.slice(detailsStart, detailsStart + 1400);
    expect(details).toContain('registryCredentialsAllowed: false');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(dockerfile).toContain('COPY Scripts/rb_sa_bank_edge_images_build_001.py');
    expect(dockerfile).toContain('COPY EdgeNode.Service');
    expect(dockerfile).toContain('COPY Tools/mcp-bank-server');
    expect(dockerfile).toContain('COPY Infrastructure/edge-nodes/gateway');
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-SA-BANK-EDGE-IMAGES-BUILD-001.yaml'
    );
    const dispatchStart = source.indexOf(
      '} else if (runbookId === SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID)'
    );
    const dispatch = source.slice(dispatchStart, dispatchStart + 600);
    expect(dispatch).toContain('await dispatchSimplePythonRunbookAsync(');
  });

  it('binds dispatch to the reviewed script and preserves failure routing', () => {
    const dispatchStart = source.indexOf(
      '} else if (runbookId === SA_BANK_EDGE_OBSERVERS_ROLLOUT_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = source.slice(dispatchStart, dispatchStart + 1800);
    expect(dispatch).toContain('await dispatchSimplePythonRunbookAsync(');
    expect(dispatch).toContain("path.join('Scripts', 'rb_sa_bank_edge_observers_rollout_001.py')");
    expect(dispatch).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dispatch).toContain(
      'buildRunbookExecutionMessage(SA_BANK_EDGE_OBSERVERS_ROLLOUT_RUNBOOK_ID'
    );
  });

  it('packages pinned Helm, the script, chart, spec, and all seven bank profiles', () => {
    expect(dockerfile).toContain('ARG HELM_VERSION=v4.2.3');
    expect(dockerfile).toContain(
      'ARG HELM_SHA256=e9b88b4ee95b18c706839c28d3a0220e5bc470e9cd9262410c90793c45ff8b7c'
    );
    expect(dockerfile).toContain(
      'COPY Scripts/rb_sa_bank_edge_observers_rollout_001.py'
    );
    expect(dockerfile).toContain(
      'COPY Infrastructure/edge-nodes/helm/korenet-edge'
    );
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml'
    );
    for (const bank of ['absa', 'standard_bank', 'fnb', 'capitec', 'investec', 'nedbank', 'bidvest']) {
      expect(dockerfile).toContain(`COPY Infrastructure/edge-nodes/configs/${bank}.yaml`);
    }
  });

  it('registers and packages the passwordless PostgreSQL principal bootstrap', () => {
    expect(source).toContain(`'${postgresRunbookId}'`);
    expect(source).toContain(
      "parseBooleanEnv(\n      'RUNBOOK_DISABLE_SA_BANK_EDGE_POSTGRES_BOOTSTRAP'"
    );

    const detailsStart = source.indexOf(
      "scriptPath: 'Scripts/rb_sa_bank_edge_postgres_bootstrap_001.py'"
    );
    expect(detailsStart).toBeGreaterThan(0);
    const details = source.slice(detailsStart, detailsStart + 1800);
    expect(details).toContain('movesMoney: false');
    expect(details).toContain('shadowModeOnly: true');
    expect(details).toContain('passwordAuthenticationAllowed: false');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain('exactIdentityObjectIdsRequired: true');

    const dispatchStart = source.indexOf(
      '} else if (runbookId === SA_BANK_EDGE_POSTGRES_BOOTSTRAP_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = source.slice(dispatchStart, dispatchStart + 1800);
    expect(dispatch).toContain('await dispatchSimplePythonRunbookAsync(');
    expect(dispatch).toContain(
      "path.join('Scripts', 'rb_sa_bank_edge_postgres_bootstrap_001.py')"
    );
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dockerfile).toContain(
      'COPY Scripts/rb_sa_bank_edge_postgres_bootstrap_001.py'
    );
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001.yaml'
    );
  });

  it('registers and packages the reviewed Terraform infrastructure runner', () => {
    expect(source).toContain(`'${postgresInfraRunbookId}'`);
    const detailsStart = source.indexOf(
      "scriptPath: 'Scripts/rb_sa_bank_edge_postgres_infra_001.py'"
    );
    expect(detailsStart).toBeGreaterThan(0);
    const details = source.slice(detailsStart, detailsStart + 1800);
    expect(details).toContain('passwordAuthenticationAllowed: false');
    expect(details).toContain('publicNetworkAccessAllowed: false');
    expect(details).toContain('destructivePlanAllowed: false');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');

    const dispatchStart = source.indexOf(
      '} else if (runbookId === SA_BANK_EDGE_POSTGRES_INFRA_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    expect(source.slice(dispatchStart, dispatchStart + 1600)).toContain(
      "path.join('Scripts', 'rb_sa_bank_edge_postgres_infra_001.py')"
    );
    expect(dockerfile).toContain('ARG TERRAFORM_VERSION=1.13.3');
    expect(dockerfile).toContain(
      'ARG TERRAFORM_SHA256=71fc43d92ea09907be5d416d2405a6a9c2d1ceaed633f5e175c0af26e8c4b365'
    );
    expect(dockerfile).toContain('COPY Infrastructure/edge-nodes/terraform');
    expect(dockerfile).toContain(
      'COPY Scripts/rb_sa_bank_edge_postgres_infra_001.py'
    );
  });
});