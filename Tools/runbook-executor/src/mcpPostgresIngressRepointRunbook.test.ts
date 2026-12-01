import fs from 'node:fs';
import path from 'node:path';
import { SCRIPT_RUNBOOK_SCRIPTS } from './scriptRunbookRegistry';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const manifest = fs.readFileSync(
  path.resolve(__dirname, '..', 'runtime-payload-manifest.txt'),
  'utf8',
);
const stager = fs.readFileSync(
  path.join(root, 'Scripts', 'deploy', 'stage-runbook-executor-context.ps1'),
  'utf8',
);
const spec = fs.readFileSync(
  path.join(root, 'config', 'runbooks', 'RB-MCP-POSTGRES-INGRESS-REPOINT-001.yaml'),
  'utf8',
);
const script = fs.readFileSync(
  path.join(root, 'Scripts', 'rb_mcp_postgres_ingress_repoint_001.py'),
  'utf8',
);

describe('mcp-postgres ingress repoint runbook registration', () => {
  test('registers, dispatches, audits failures, and packages both artifacts', () => {
    expect(source).toContain("'RB-MCP-POSTGRES-INGRESS-REPOINT-001'");
    expect(source).toContain('runbookId: MCP_POSTGRES_INGRESS_REPOINT_RUNBOOK_ID');
    expect(source).toContain('runbookId === MCP_POSTGRES_INGRESS_REPOINT_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_mcp_postgres_ingress_repoint_001.py')");
    expect(source).toContain("publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'");
    expect(source).toContain("specPath: 'config/runbooks/RB-MCP-POSTGRES-INGRESS-REPOINT-001.yaml'");
    expect(dockerfile).toContain('COPY Scripts/rb_mcp_postgres_ingress_repoint_001.py');
    expect(dockerfile).toContain('COPY config/runbooks/RB-MCP-POSTGRES-INGRESS-REPOINT-001.yaml');
    expect(manifest).toContain(
      'Scripts/rb_mcp_postgres_ingress_repoint_001.py|Scripts/rb_mcp_postgres_ingress_repoint_001.py',
    );
    expect(manifest).toContain(
      'config/runbooks/RB-MCP-POSTGRES-INGRESS-REPOINT-001.yaml|config/runbooks/RB-MCP-POSTGRES-INGRESS-REPOINT-001.yaml',
    );
    expect(stager).toContain('"Scripts/rb_mcp_postgres_ingress_repoint_001.py"');
    expect(stager).toContain('Copy-RepoPath "config/runbooks/RB-MCP-POSTGRES-INGRESS-REPOINT-001.yaml"');
    expect(SCRIPT_RUNBOOK_SCRIPTS['RB-MCP-POSTGRES-INGRESS-REPOINT-001']).toBe(
      'Scripts/rb_mcp_postgres_ingress_repoint_001.py',
    );
  });

  test('spec carries the governed non-financial contract', () => {
    expect(spec).toContain('confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-MCP-POSTGRES-INGRESS-REPOINT-001"');
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('setsCustomerVisible: true');
    expect(spec).toContain('idempotent: true');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('executionIntentRequired: true');
    expect(spec).toContain('dryRunByDefault: true');
    expect(spec).toContain('requestedAction: REPOINT_MCP_POSTGRES_INGRESS_TO_MCP_SQL');
    expect(spec).toContain('broadPruneAllowed: false');
    expect(spec).toContain('strategy: restore-captured-ingress');
  });

  test('handler is pinned to the single fixed target', () => {
    expect(script).toContain('NAMESPACE = "korenet-copilot"');
    expect(script).toContain('INGRESS_NAME = "mcp-postgres"');
    expect(script).toContain('SOURCE_SERVICE = "mcp-postgres"');
    expect(script).toContain('TARGET_SERVICE = "mcp-sql"');
    expect(script).toContain('SERVICE_PORT = 8080');
    expect(script).toContain('"--type=json"');
    expect(script).toContain('REQUESTED_ACTION = "REPOINT_MCP_POSTGRES_INGRESS_TO_MCP_SQL"');
  });
});
