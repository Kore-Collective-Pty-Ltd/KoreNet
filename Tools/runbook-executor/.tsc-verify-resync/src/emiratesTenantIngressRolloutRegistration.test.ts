import fs from 'fs';
import path from 'path';

const root = path.resolve(__dirname, '../../..');
const read = (relativePath: string): string =>
  fs.readFileSync(path.join(root, relativePath), 'utf8');

describe('Emirates tenant ingress rollout registration', () => {
  const runbookId = 'RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001';
  const index = read('Tools/runbook-executor/src/index.ts');

  it('binds the governed executor catalog and dispatch path', () => {
    expect(index).toContain('const EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID =');
    const registrationStart = index.indexOf(
      'runbookId: EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID'
    );
    expect(registrationStart).toBeGreaterThan(0);
    const registration = index.slice(registrationStart, registrationStart + 2200);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain(
      "requiredParams: ['ingressManifestSha256', 'executionIntentObject']"
    );
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: true');
    expect(registration).toContain('directExecutionSupported: true');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");
    expect(index).toContain("scriptPath: 'Scripts/rb_emirates_tenant_ingress_rollout_001.py'");
    expect(index).toContain(
      '} else if (runbookId === EMIRATES_TENANT_INGRESS_ROLLOUT_RUNBOOK_ID)'
    );
    expect(index).toContain(
      "path.join('Scripts', 'rb_emirates_tenant_ingress_rollout_001.py')"
    );
  });

  it('packages and stages every runtime dependency', () => {
    const dockerfile = read('Tools/runbook-executor/Dockerfile');
    const stager = read('Scripts/deploy/stage-runbook-executor-context.ps1');
    for (const binding of [
      'Scripts/rb_emirates_tenant_ingress_rollout_001.py',
      'Infrastructure/k8s/korenet-portal/ingress.yaml',
      `config/runbooks/${runbookId}.yaml`,
    ]) {
      expect(dockerfile).toContain(`COPY ${binding}`);
    }
    expect(stager).toContain('"Scripts/rb_emirates_tenant_ingress_rollout_001.py"');
    expect(stager).toContain(
      'Copy-RepoPath "Infrastructure/k8s/korenet-portal/ingress.yaml"'
    );
    expect(stager).toContain(`Copy-RepoPath "config/runbooks/${runbookId}.yaml"`);
    expect(stager).toContain(
      'Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-ingress-rollout.yaml"'
    );
  });

  it('binds spec, RBAC, bootstrap, handler, and handler tests', () => {
    const spec = read(`config/runbooks/${runbookId}.yaml`);
    const rbac = read(
      'deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-ingress-rollout.yaml'
    );
    const workflow = read('.github/workflows/runbook-executor-bootstrap-rollout.yml');
    expect(spec).toContain('automaticExactSnapshotRollback: true');
    expect(spec).toContain('additiveOnly: true');
    expect(spec).toContain('preservesUnrelatedLiveIngressState: true');
    expect(spec).toContain('servicePort: 80');
    expect(spec).toContain('endpointPort: 8080');
    expect(spec).toContain('readyEndpointSliceAfterMutationOnTargetPort8080');
    expect(spec).toContain('expectedStatus: 401');
    expect(spec).toContain('attempts: 25');
    expect(spec).toContain('delaySeconds: 5');
    expect(spec).toContain('maximumSleepSeconds: 120');
    expect(spec).toContain('measuredNginxReloadSeconds: 86');
    expect(spec).toContain('boundedIngressControllerConvergence');
    expect(rbac).toContain('resourceNames: ["korenet-portal"]');
    expect(rbac).not.toMatch(/resources: \["secrets"|"deployments"|"services"/);
    expect(workflow).toContain(
      'kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-ingress-rollout.yaml'
    );
    expect(
      fs.existsSync(path.join(root, 'Scripts/rb_emirates_tenant_ingress_rollout_001.py'))
    ).toBe(true);
    expect(
      fs.existsSync(path.join(root, 'tests/test_rb_emirates_tenant_ingress_rollout_001.py'))
    ).toBe(true);
  });
});
