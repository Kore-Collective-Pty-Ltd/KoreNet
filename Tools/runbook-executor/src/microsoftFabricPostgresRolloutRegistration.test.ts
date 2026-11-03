import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
const handler = readFileSync(join(__dirname, 'microsoftFabricPostgresRolloutRunbook.ts'), 'utf8');
const spec = readFileSync(
  resolve(__dirname, '..', '..', '..', 'config', 'runbooks', 'RB-MICROSOFT-FABRIC-POSTGRES-ROLLOUT-001.yaml'),
  'utf8',
);
const rbac = readFileSync(
  resolve(__dirname, '..', '..', '..', 'deploy', 'k8s', 'mcp-runbook-executor', 'rbac-microsoftfabric-postgres-rollout.yaml'),
  'utf8',
);

test('registers the Fabric PostgreSQL rollout with mandatory gates', () => {
  const start = source.indexOf('runbookId: MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID,');
  expect(start).toBeGreaterThan(0);
  const end = source.indexOf('\n  },', start);
  const registration = source.slice(start, end);
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  expect(registration).toContain('executable: true');
  expect(registration).toContain("executionPath: 'in-process-kubernetes-deployment-rollout'");
  expect(registration).toContain('movesMoney: false');
  expect(registration).toContain("risk: 'HIGH'");
  expect(source).toContain('dispatchMicrosoftFabricPostgresRolloutRunbook(');
  expect(source).toContain("'korenet-infrastructure-errors'");
});

test('pins exact deployment, digests, PostgreSQL evidence, and rollback', () => {
  expect(handler).toContain("const NAMESPACE = 'korenet'");
  expect(handler).toContain("const DEPLOYMENT = 'korenet-akskoreneet-microsoftfabric-integration'");
  expect(handler).toContain('sha256:7c521f669610847fa02a57a08e597addd27fa10ae13ab757c786fc256020305e');
  expect(handler).toContain('sha256:c7d68ee0112459d945f7023256a0589e476f9d4ae497ea93caa5a002ef9415a0');
  expect(handler).not.toContain(':20260817-e2efinal');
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
