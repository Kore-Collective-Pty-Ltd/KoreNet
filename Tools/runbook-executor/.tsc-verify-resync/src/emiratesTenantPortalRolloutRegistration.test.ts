import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const dockerfile = readFileSync(resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = readFileSync(resolve(root, 'config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml'), 'utf8');
const rbac = readFileSync(resolve(root, 'deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-portal-rollout.yaml'), 'utf8');
const workflow = readFileSync(resolve(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'), 'utf8');
const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');

describe('Emirates tenant portal rollout registration', () => {
  test('binds the gated catalog, listing, script dispatcher, and image package', () => {
    expect(source).toContain("'RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001'");
    expect(source).toContain("'RUNBOOK_DISABLE_EMIRATES_TENANT_PORTAL_ROLLOUT_001'");
    expect(source).toContain("path.join('Scripts', 'rb_emirates_tenant_portal_rollout_001.py')");
    expect(source).toContain('eligibleOnlyAfterArming: true');
    expect(source).toContain('approvalEnvelopeRequired: true');
    expect(dockerfile).toContain('COPY Scripts/rb_emirates_tenant_portal_rollout_001.py');
    expect(dockerfile).toContain('COPY config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml');
    expect(workflow).toContain('kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-portal-rollout.yaml');
    expect(stager).toContain('Scripts/rb_emirates_tenant_portal_rollout_001.py');
    expect(stager).toContain('config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml');
  });

  test('documents mandatory gates and prohibits financial activation', () => {
    expect(spec).toContain('pnrPreflight: required');
    expect(spec).toContain('rs256ApprovalEnvelope: required');
    expect(spec).toContain('singleUseNonce: required');
    expect(spec).toContain('changeFreezeEvaluation: required');
    expect(spec).toContain('payment-rail activation');
    expect(spec).toContain('inline: forbidden');
  });

  test('limits named resources and does not grant secret mutation', () => {
    expect(rbac).toContain('resourceNames: ["korenet-portal"]');
    expect(rbac).toContain('resourceNames: ["korenet-portal-data"]');
    expect(rbac).not.toContain('resources: ["secrets"]');
    expect(rbac).not.toContain('resources: ["pods"]');
    expect(workflow).toContain('can-i patch deployments.apps/korenet-portal');
    expect(workflow).toContain('can-i patch deployments.apps/emirates-bank-edge');
    expect(workflow).toContain('can-i get secrets/kore-security-secrets');
  });
});
