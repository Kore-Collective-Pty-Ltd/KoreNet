import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '../../..');
const workflow = fs.readFileSync(
  path.join(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'),
  'utf8',
);

function readRbac(name: string): string {
  return fs.readFileSync(path.join(root, 'deploy/k8s/mcp-runbook-executor', name), 'utf8');
}

describe('default app KoreNet API rollout RBAC', () => {
  const rbac = readRbac('rbac-default-app-korenet-api-rollout.yaml');

  test('grants only the default/korenet-api deployment permissions to the executor service account', () => {
    expect(rbac).toContain('name: default-app-korenet-api-rollout-executor');
    expect(rbac).toContain('namespace: default');
    expect(rbac).toContain('resources: ["deployments"]');
    expect(rbac).toContain('resourceNames: ["korenet-api"]');
    expect(rbac).toContain('verbs: ["get", "patch", "watch"]');
    expect(rbac).toContain('name: mcp-runbook-executor-sa');
    expect(rbac).toContain('namespace: korenet-copilot');
    expect(rbac).not.toContain('resources: ["*"]');
    expect(rbac).not.toContain('verbs: ["*"]');
    expect(rbac).not.toContain('create');
    expect(rbac).not.toContain('delete');
    expect(rbac).not.toContain('update');
  });

  test('is applied and verified by the bootstrap rollout workflow', () => {
    expect(workflow).toContain(
      'kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-default-app-korenet-api-rollout.yaml',
    );
    for (const verb of ['get', 'patch', 'watch']) {
      expect(workflow).toContain(`kubectl auth can-i ${verb} deployment/korenet-api`);
    }
  });
});

describe('treasury control plane rollout RBAC', () => {
  const rbac = readRbac('rbac-treasury-control-plane-rollout.yaml');

  test('grants only the treasury-token-control-plane deployment permissions to the executor service account', () => {
    expect(rbac).toContain('name: treasury-control-plane-rollout-executor');
    expect(rbac).toContain('namespace: default');
    expect(rbac).toContain('resources: ["deployments"]');
    expect(rbac).toContain('resourceNames: ["treasury-token-control-plane"]');
    expect(rbac).toContain('verbs: ["get", "patch", "watch"]');
    expect(rbac).toContain('name: mcp-runbook-executor-sa');
    expect(rbac).toContain('namespace: korenet-copilot');
    expect(rbac).not.toContain('resources: ["*"]');
    expect(rbac).not.toContain('verbs: ["*"]');
    expect(rbac).not.toContain('create');
    expect(rbac).not.toContain('delete');
    expect(rbac).not.toContain('update');
  });

  test('is applied and verified by the bootstrap rollout workflow', () => {
    expect(workflow).toContain(
      'kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-treasury-control-plane-rollout.yaml',
    );
    for (const verb of ['get', 'patch', 'watch']) {
      expect(workflow).toContain(`kubectl auth can-i ${verb} deployment/treasury-token-control-plane`);
    }
  });
});
