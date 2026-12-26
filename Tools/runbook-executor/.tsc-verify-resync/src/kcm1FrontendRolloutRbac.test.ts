import fs from 'node:fs';
import path from 'node:path';

test('grants only the KCM1 rollout permissions to the executor service account', () => {
  const root = path.resolve(__dirname, '../../..');
  const rbac = fs.readFileSync(
    path.join(root, 'deploy/k8s/mcp-runbook-executor/rbac-kcm1-frontend-rollout.yaml'),
    'utf8',
  );
  const workflow = fs.readFileSync(
    path.join(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'),
    'utf8',
  );

  expect(rbac).toContain('name: kcm1-frontend-rollout-executor');
  expect(rbac).toContain('namespace: default');
  expect(rbac).toContain('resources: ["deployments"]');
  expect(rbac).toContain('resourceNames: ["kcm1-frontend"]');
  expect(rbac).toContain('verbs: ["get", "patch", "watch"]');
  expect(rbac).toContain('resources: ["pods"]');
  expect(rbac).toContain('verbs: ["get", "list"]');
  expect(rbac).toContain('name: mcp-runbook-executor-sa');
  expect(rbac).toContain('namespace: korenet-copilot');
  expect(rbac).not.toContain('secrets');
  expect(rbac).not.toContain('ingresses');
  expect(rbac).not.toContain('resources: ["*"]');
  expect(rbac).not.toContain('verbs: ["*"]');

  expect(workflow).toContain(
    'kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-kcm1-frontend-rollout.yaml',
  );
  for (const verb of ['get', 'patch', 'watch']) {
    expect(workflow).toContain(`kubectl auth can-i ${verb} deployment/kcm1-frontend`);
  }
});
