import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const root = join(__dirname, '..', '..', '..');
const read = (rel: string): string => readFileSync(join(root, rel), 'utf8');

describe('RB-MCP-CATALOG-PORT-REPAIR-001 registration', () => {
  const source = read('Tools/runbook-executor/src/index.ts');

  it('is registered with the same posture as the catalogue sync runbook', () => {
    const start = source.indexOf("runbookId: MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID");
    expect(start).toBeGreaterThan(0);
    const registration = source.slice(start, source.indexOf('},', start));
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain("executionPath: 'in-process-kubernetes-configmap-sync'");
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain("'expectedRepairs'");
    expect(registration).toContain("specPath: 'config/runbooks/RB-MCP-CATALOG-PORT-REPAIR-001.yaml'");
  });

  it('is dispatched and routes failures to the infrastructure topic', () => {
    expect(source).toContain('dispatchMcpCatalogPortRepairRunbook(');
    const branch = source.indexOf('runbookId === MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID');
    expect(branch).toBeGreaterThan(0);
    expect(source.slice(branch, branch + 1500)).toContain("'korenet-infrastructure-errors'");
  });

  it('ships its spec, RBAC and bootstrap apply line', () => {
    const spec = read('config/runbooks/RB-MCP-CATALOG-PORT-REPAIR-001.yaml');
    expect(spec).toContain('runbookId: RB-MCP-CATALOG-PORT-REPAIR-001');
    expect(spec).toContain('dryRunFirst: required');
    expect(spec).toContain('expectedRepairs');
    expect(spec).toContain('adding, removing, or re-keying catalogue entries');

    const rbac = read('deploy/k8s/mcp-runbook-executor/rbac-mcp-catalog-port-repair.yaml');
    expect(rbac).toContain('resourceNames: ["chat-gateway-mcp-hub"]');
    expect(rbac).toContain('resources: ["services"]');
    expect(rbac).not.toMatch(/verbs: \[[^\]]*"(create|delete|update)"/);

    const bootstrap = read('.github/workflows/runbook-executor-bootstrap-rollout.yml');
    expect(bootstrap).toContain('rbac-mcp-catalog-port-repair.yaml');
  });

  it('the handler only ever rewrites the port and only in korenet-copilot', () => {
    const handler = read('Tools/runbook-executor/src/mcpCatalogPortRepairRunbook.ts');
    expect(handler).toContain("const NAMESPACE = 'korenet-copilot'");
    expect(handler).toContain("const CONFIG_MAP = 'chat-gateway-mcp-hub'");
    expect(handler).toContain('const MINIMUM_BASELINE_ENTRIES = 122');
    expect(handler).toContain('REPAIRABLE_NAMESPACES = new Set([NAMESPACE])');
    expect(handler).toContain('resourceVersion');
    expect(handler).toContain('rollback restored the exact original catalog');
    // applyPlan maps 1:1 over the existing servers; it must never append or filter entries.
    const apply = handler.slice(handler.indexOf('function applyPlan'), handler.indexOf('function patchCatalog'));
    expect(apply).toContain('servers.map(');
    expect(apply).not.toContain('.push(');
    expect(apply).not.toContain('.filter(');
    expect(apply).not.toContain('.splice(');
  });
});
