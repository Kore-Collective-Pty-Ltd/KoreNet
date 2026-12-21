import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * Regression guard.
 *
 * The go-live preflight config-repair registration (#6006) and the stateless
 * MCP HTTP transport wiring (#5949) were both silently removed by #6020, which
 * merged a branch cut before either landed. The resulting executor still
 * shipped `statelessMcpHttp.ts` and the repair Python script, so nothing failed
 * to build - the wiring was simply gone, the repair runbook became unreachable,
 * and the cross-replica "false cancellation" behaviour returned.
 *
 * These assertions pin the wiring itself, not just the presence of the files,
 * so a stale-branch merge cannot quietly revert it again.
 */
describe('mcp go-live preflight config repair registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const runbookId = 'RB-MCP-GOLIVE-PREFLIGHT-CONFIG-REPAIR-001';

  it('declares the runbook id constant', () => {
    expect(source).toContain(`'${runbookId}'`);
  });

  it('registers the fail-closed metadata contract', () => {
    const start = source.indexOf('MCP_GOLIVE_PREFLIGHT_CONFIG_REPAIR_RUNBOOK_ID,');
    expect(start).toBeGreaterThan(0);
    const details = source.slice(start, start + 1800);

    expect(details).toContain("executionPath: 'python-script'");
    expect(details).toContain('movesMoney: false');
    expect(details).toContain('setsCustomerVisible: false');
    expect(details).toContain('idempotent: true');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${runbookId}'`);
    expect(details).toContain('autoRollbackOnFailure: true');
    expect(details).toContain("risk: 'HIGH'");
  });

  it('binds dispatch to the reviewed Python script and preserves failure routing', () => {
    const dispatchStart = source.indexOf(
      '} else if (runbookId === MCP_GOLIVE_PREFLIGHT_CONFIG_REPAIR_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatch = source.slice(dispatchStart, dispatchStart + 1800);

    expect(dispatch).toContain(
      "path.join('Scripts', 'rb_mcp_golive_preflight_config_repair_001.py')"
    );
    expect(dispatch).toContain(
      "publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'"
    );
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
  });

  it('keeps the stateless MCP HTTP transport wired into the /mcp route', () => {
    expect(source).toContain("import { handleStatelessMcpHttpRequest } from './statelessMcpHttp'");
    expect(source).toContain("const MCP_HTTP_STATELESS = process.env['MCP_HTTP_STATELESS'] !== 'false'");
    expect(source).toContain('await handleStatelessMcpHttpRequest(createMcpServer, req, res)');
  });
});
