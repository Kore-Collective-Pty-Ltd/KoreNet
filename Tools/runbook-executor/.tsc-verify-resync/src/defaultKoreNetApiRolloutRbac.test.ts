import fs from 'node:fs';
import path from 'node:path';

test('grants only the default KoreNet API rollout permissions to the executor service account', () => {
  const root = path.resolve(__dirname, '../../..');
  const rbac = fs.readFileSync(
    path.join(root, 'deploy/k8s/mcp-runbook-executor/rbac-default-korenet-api-rollout.yaml'),
    'utf8',
  );
  const workflow = fs.readFileSync(
    path.join(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'),
    'utf8',
  );

  expect(rbac).toContain('name: default-korenet-api-rollout-executor');
  expect(rbac).toContain('namespace: default');
  expect(rbac).toContain('resources: ["deployments"]');
  expect(rbac).toContain('resourceNames: ["korenet-korenet-api"]');
  expect(rbac).toContain('verbs: ["get", "patch", "watch"]');
  expect(rbac).toContain('name: mcp-runbook-executor-sa');
  expect(rbac).toContain('namespace: korenet-copilot');
  expect(rbac).not.toContain('resources: ["*"]');
  expect(rbac).not.toContain('verbs: ["*"]');
  expect(rbac).not.toContain('create');
  expect(rbac).not.toContain('delete');
  expect(rbac).not.toContain('update');

  expect(workflow).toContain(
    'kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-default-korenet-api-rollout.yaml',
  );
  for (const verb of ['get', 'patch', 'watch']) {
    expect(workflow).toContain(`kubectl auth can-i ${verb} deployment/korenet-korenet-api`);
  }
});
