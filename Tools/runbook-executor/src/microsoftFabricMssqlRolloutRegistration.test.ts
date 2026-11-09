import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
const handler = readFileSync(join(__dirname, 'microsoftFabricMssqlRolloutRunbook.ts'), 'utf8');
const spec = readFileSync(
  resolve(__dirname, '..', '..', '..', 'config', 'runbooks', 'RB-MICROSOFT-FABRIC-MSSQL-ROLLOUT-001.yaml'),
  'utf8',
);
const rbac = readFileSync(
  resolve(__dirname, '..', '..', '..', 'deploy', 'k8s', 'mcp-runbook-executor', 'rbac-microsoftfabric-mssql-rollout.yaml'),
  'utf8',
);

test('registers the Fabric Azure SQL rollout with mandatory gates', () => {
  const start = source.indexOf('runbookId: MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID,');
  expect(start).toBeGreaterThan(0);
  const end = source.indexOf('\n  },', start);
  const registration = source.slice(start, end);
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  expect(registration).toContain('executable: true');
  expect(registration).toContain("executionPath: 'in-process-kubernetes-deployment-rollout'");
  expect(registration).toContain('movesMoney: false');
  expect(registration).toContain("risk: 'HIGH'");
  expect(source).toContain('dispatchMicrosoftFabricMssqlRolloutRunbook(');
  expect(source).toContain("'korenet-infrastructure-errors'");
});

test('pins exact deployment, approval-bound immutable digests, and rollback', () => {
  expect(handler).toContain("const NAMESPACE = 'korenet'");
  expect(handler).toContain("const DEPLOYMENT = 'korenet-akskoreneet-microsoftfabric-integration'");
  expect(handler).toContain('microsoftfabric-integration@sha256:[0-9a-f]{64}');
  expect(handler).toContain('image and rollbackImage must differ');
  expect(handler).toContain('latestBalanceMismatchCount');
  expect(handler).toContain('anti-reversion image verification failed');
  expect(handler).not.toMatch(/\b(?:execute|dispatch|initiate|submit)\w*(?:payment|settlement)\w*\s*\(/i);
});

test('documents governance and grants only exact Deployment RBAC', () => {
  expect(spec).toContain('pnrPreflight: required');
  expect(spec).toContain('rs256ApprovalEnvelope: required');
  expect(spec).toContain('singleUseNonce: required');
  expect(spec).toContain('changeFreezeEvaluation: required');
  expect(spec).toContain('automatic: true');
  expect(spec).toContain('inline: forbidden');
  expect(rbac).toContain('namespace: korenet');
  expect(rbac).toContain('resourceNames: ["korenet-akskoreneet-microsoftfabric-integration"]');
  expect(rbac).toContain('verbs: ["get", "patch", "watch"]');
  expect(rbac).not.toContain('ClusterRole');
});
