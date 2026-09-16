import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
const handler = readFileSync(join(__dirname, 'mcpCatalogSyncRunbook.ts'), 'utf8');
const spec = readFileSync(
  resolve(__dirname, '..', '..', '..', 'config', 'runbooks', 'RB-MCP-CATALOG-SYNC-001.yaml'),
  'utf8',
);
const rbac = readFileSync(
  resolve(__dirname, '..', '..', '..', 'deploy', 'k8s', 'mcp-runbook-executor', 'rbac-mcp-catalog-sync.yaml'),
  'utf8',
);
const bootstrap = readFileSync(
  resolve(__dirname, '..', '..', '..', '.github', 'workflows', 'runbook-executor-bootstrap-rollout.yml'),
  'utf8',
);
const deployment = readFileSync(
  resolve(__dirname, '..', '..', '..', 'deploy', 'k8s', 'mcp-runbook-executor', 'deployment.yaml'),
  'utf8',
);

test('registers the MCP catalogue sync with mandatory gates', () => {
  const start = source.indexOf('runbookId: MCP_CATALOG_SYNC_RUNBOOK_ID,');
  expect(start).toBeGreaterThan(0);
  const end = source.indexOf('\n  },', start);
  const registration = source.slice(start, end);
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  expect(registration).toContain('executable: true');
  expect(registration).toContain("executionPath: 'in-process-kubernetes-configmap-sync'");
  expect(registration).toContain('movesMoney: false');
  expect(registration).toContain("risk: 'HIGH'");
  expect(source).toContain('dispatchMcpCatalogSyncRunbook(');
  expect(source).toContain("'korenet-infrastructure-errors'");
});

test('pins exact additive scope, baseline, internal verification, and rollback', () => {
  expect(handler).toContain("const NAMESPACE = 'korenet-copilot'");
  expect(handler).toContain("const CONFIG_MAP = 'chat-gateway-mcp-hub'");
  expect(handler).toContain("const CATALOG_REVISION = 'logicapps-v1.1'");
  expect(handler).toContain('const MINIMUM_BASELINE_ENTRIES = 122');
  expect(handler).toContain("key: 'logicapps'");
  expect(handler).toContain('resourceVersion');
  expect(handler).toContain('rollback restored the exact original catalog');
  expect(handler).toContain('chat-gateway.korenet-copilot.svc.cluster.local');
  expect(handler).not.toMatch(/\b(?:execute|dispatch|initiate|submit)\w*(?:payment|settlement)\w*\s*\(/i);
});

test('documents governance and grants only exact ConfigMap RBAC', () => {
  expect(spec).toContain('pnrPreflight: required');
  expect(spec).toContain('rs256ApprovalEnvelope: required');
  expect(spec).toContain('singleUseNonce: required');
  expect(spec).toContain('changeFreezeEvaluation: required');
  expect(spec).toContain('preserveUnknownEntries: { required: true, exact: true }');
  expect(rbac).toContain('namespace: korenet-copilot');
  expect(rbac).toContain('resourceNames: ["chat-gateway-mcp-hub"]');
  expect(rbac).toContain('verbs: ["get", "patch"]');
  expect(rbac).not.toContain('ClusterRole');
  expect(rbac).not.toContain('delete');
  expect(bootstrap).toContain('kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-mcp-catalog-sync.yaml');
  expect(bootstrap).toContain('get configmap/chat-gateway-mcp-hub');
  expect(bootstrap).toContain('patch configmap/chat-gateway-mcp-hub');
  expect(bootstrap).toContain('"revisionHistoryLimit": 0');
  expect(bootstrap).toContain('DEPLOYMENT_SNAPSHOT="$(mktemp)"');
  expect(bootstrap).toContain('"op":"test","path":"/metadata/uid"');
  expect(bootstrap).toContain('"op":"replace","path":"/spec/template"');
  expect(bootstrap).toContain('--type=json --patch-file "${DEPLOYMENT_SNAPSHOT}"');
  expect(bootstrap).not.toContain('rollout undo');
  expect(deployment).toContain('revisionHistoryLimit: 0');
});
