import fs from 'fs';
import path from 'path';

const root = path.resolve(__dirname, '../../..');
const read = (relativePath: string): string =>
  fs.readFileSync(path.join(root, relativePath), 'utf8');

describe('FNB edge dormant deployment registration', () => {
  const runbookId = 'RB-FNB-EDGE-DEPLOY-001';
  const index = read('Tools/runbook-executor/src/index.ts');

  it('binds the governed executor catalog and dispatch path', () => {
    expect(index).toContain("const FNB_EDGE_DEPLOY_RUNBOOK_ID = 'RB-FNB-EDGE-DEPLOY-001'");
    const registrationStart = index.indexOf('runbookId: FNB_EDGE_DEPLOY_RUNBOOK_ID');
    expect(registrationStart).toBeGreaterThan(0);
    const registration = index.slice(registrationStart, registrationStart + 2200);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain(
      "requiredParams: ['manifestSha256', 'imageDigest', 'executionIntentObject']"
    );
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: false');
    expect(registration).toContain('directExecutionSupported: true');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");
    expect(index).toContain("scriptPath: 'Scripts/rb_fnb_edge_deploy_001.py'");
    expect(index).toContain('} else if (runbookId === FNB_EDGE_DEPLOY_RUNBOOK_ID)');
    expect(index).toContain("path.join('Scripts', 'rb_fnb_edge_deploy_001.py')");
  });

  it('packages and stages every runtime dependency', () => {
    const dockerfile = read('Tools/runbook-executor/Dockerfile');
    const stager = read('Scripts/deploy/stage-runbook-executor-context.ps1');
    for (const binding of [
      'Scripts/rb_fnb_edge_deploy_001.py',
      'services/fnb-edge/k8s.yaml',
      `config/runbooks/${runbookId}.yaml`,
    ]) {
      expect(dockerfile).toContain(`COPY ${binding}`);
    }
    expect(stager).toContain('"Scripts/rb_fnb_edge_deploy_001.py"');
    expect(stager).toContain('Copy-RepoPath "services/fnb-edge/k8s.yaml"');
    expect(stager).toContain(`Copy-RepoPath "config/runbooks/${runbookId}.yaml"`);
    expect(stager).toContain(
      'Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-fnb-edge-deploy.yaml"'
    );
  });

  it('binds spec, RBAC, bootstrap, script, and script tests', () => {
    const spec = read(`config/runbooks/${runbookId}.yaml`);
    const rbac = read('deploy/k8s/mcp-runbook-executor/rbac-fnb-edge-deploy.yaml');
    const workflow = read('.github/workflows/runbook-executor-bootstrap-rollout.yml');

    expect(spec).toContain('dryRunByDefault: true');
    // Owner directive 2026-09-30: edge reports degraded (readyz 200) while FNB
    // transport credentials are absent; module stays up, proxied calls refuse.
    expect(spec).toContain('expectsDormantNotReady: false');
    expect(spec).toContain('expectsDormantDegraded: true');
    expect(spec).toContain('readyzStatus: 200');
    expect(spec).toContain('transportMode: none');
    expect(spec).toContain('immutableImageDigestBinding');
    expect(spec).toContain('readinessReportsDegradedWithUnmetRequirements');
    expect(spec).toContain('noIngressCreated');
    expect(spec).toContain('scriptPath: Scripts/rb_fnb_edge_deploy_001.py');

    // The runbook must not be able to publish the edge or switch callers onto it.
    for (const forbidden of ['ingress', 'fnbApiUseSovereignStack', 'secret', 'vault']) {
      expect(spec).toContain(`  - ${forbidden}`);
    }

    // RBAC must bind the pod's actual ServiceAccount, and grant no secret access.
    expect(rbac).toContain('name: mcp-runbook-executor-sa');
    expect(rbac).toContain('resourceNames: ["fnb-edge"]');
    expect(rbac).not.toMatch(/resources: \[[^\]]*"secrets"/);
    expect(rbac).not.toMatch(/resources: \[[^\]]*"ingresses"/);
    expect(rbac).not.toMatch(/resources: \[[^\]]*"configmaps"/);

    expect(workflow).toContain(
      'kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-fnb-edge-deploy.yaml'
    );
    expect(fs.existsSync(path.join(root, 'Scripts/rb_fnb_edge_deploy_001.py'))).toBe(true);
    expect(fs.existsSync(path.join(root, 'tests/test_rb_fnb_edge_deploy_001.py'))).toBe(true);
  });

  it('pins the deployed manifest to an immutable digest, not a tag', () => {
    const manifest = read('services/fnb-edge/k8s.yaml');
    expect(manifest).toMatch(/korenetsacr\.azurecr\.io\/fnb-edge@sha256:[a-f0-9]{64}/);
    expect(manifest).not.toMatch(/korenetsacr\.azurecr\.io\/fnb-edge:[\w.-]+/);
    expect(manifest).not.toContain('kind: Ingress');
  });
});
