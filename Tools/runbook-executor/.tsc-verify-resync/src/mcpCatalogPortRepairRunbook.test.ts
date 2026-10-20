import {
  dispatchMcpCatalogPortRepairRunbook,
  MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID,
  parseClusterUrl,
  type PortRepairKubectlRunner,
} from './mcpCatalogPortRepairRunbook';

// Live shape observed 2026-09-24: hand-added entries omit the port (=> :80) while
// every one of those Services listens on 8080.
const SERVICE_PORTS: Record<string, number[]> = {
  'korenet-copilot/mcp-memory': [8080],
  'korenet-copilot/mcp-presence': [8080],
  'korenet-copilot/mcp-knowledge-graph': [8080],
  'korenet-copilot/mcp-korepay': [8080],
  'korenet-copilot/mcp-multi': [8080, 9090],
};

function servers(): Array<Record<string, unknown>> {
  const filler = Array.from({ length: 118 }, (_, i) => ({ key: `existing-${i}`, deployed: true, defaultBaseUrl: `https://mcp-existing-${i}.korenet.cloud/mcp` }));
  return [
    ...filler,
    { key: 'memory', kind: 'Memory', defaultBaseUrl: 'http://mcp-memory.korenet-copilot.svc.cluster.local/mcp', statusPath: '/readyz', tier: 'WriteGated', deployed: true, description: 'keep me' },
    { key: 'presence', kind: 'Mesh', defaultBaseUrl: 'http://mcp-presence.korenet-copilot.svc.cluster.local', tier: 'WriteGated', deployed: true },
    { key: 'knowledge-graph', kind: 'Memory', defaultBaseUrl: 'http://mcp-knowledge-graph.korenet-copilot.svc.cluster.local:8080/mcp', tier: 'WriteGated', deployed: true },
    { key: 'korepay', kind: 'Mcp', defaultBaseUrl: 'http://mcp-korepay.korenet-copilot.svc.cluster.local/readyz?x=1', deployed: true },
    { key: 'sentinel', kind: 'ControlPlane', defaultBaseUrl: 'http://sentinel.default.svc.cluster.local', deployed: true },
    { key: 'ghost', kind: 'Mcp', defaultBaseUrl: 'http://mcp-ghost.korenet-copilot.svc.cluster.local', deployed: true },
    { key: 'multi', kind: 'Mcp', defaultBaseUrl: 'http://mcp-multi.korenet-copilot.svc.cluster.local', deployed: true },
    { key: 'runbook', kind: 'Mcp', defaultBaseUrl: 'https://mcp-runbook-executor.korenet.cloud/mcp', deployed: true },
  ];
}

function parameters(expectedRepairs: string[], dryRun?: boolean): Record<string, unknown> {
  return {
    namespace: 'korenet-copilot',
    configMap: 'chat-gateway-mcp-hub',
    dataKey: 'mcp-hub.json',
    minimumBaselineEntries: 122,
    preserveUnknownEntries: true,
    rollbackOnFailure: true,
    expectedRepairs,
    executionIntentObject: { reason: 'repair in-cluster catalogue ports', requestedBy: 'bryan-maiden', movesMoney: false },
    ...(dryRun === undefined ? {} : { dryRun }),
  };
}

function harness(initial: Record<string, unknown> = { version: '2.0.0', custom: { preserved: true }, servers: servers() }, opts: { failPatch?: boolean } = {}) {
  let resourceVersion = 10;
  let rawCatalog = `${JSON.stringify(initial, null, 2)}\n`;
  const calls: string[][] = [];
  const runner: PortRepairKubectlRunner = (args) => {
    calls.push(args);
    if (args[2] === 'get' && args[3] === 'configmap') {
      return { status: 0, stdout: JSON.stringify({ metadata: { resourceVersion: String(resourceVersion) }, data: { 'mcp-hub.json': rawCatalog } }), stderr: '' };
    }
    if (args[2] === 'get' && args[3] === 'service') {
      const ports = SERVICE_PORTS[`${args[1]}/${args[4]}`];
      return ports ? { status: 0, stdout: ports.join(' '), stderr: '' } : { status: 1, stdout: '', stderr: 'NotFound' };
    }
    if (args[2] === 'patch') {
      if (opts.failPatch) return { status: 1, stdout: '', stderr: 'boom' };
      const patch = JSON.parse(args.at(-1) ?? '{}') as { metadata?: { resourceVersion?: string }; data?: { 'mcp-hub.json'?: string } };
      if (patch.metadata?.resourceVersion !== String(resourceVersion)) return { status: 1, stdout: '', stderr: 'Conflict' };
      rawCatalog = patch.data!['mcp-hub.json']!;
      resourceVersion += 1;
      return { status: 0, stdout: 'patched', stderr: '' };
    }
    return { status: 1, stdout: '', stderr: `unexpected ${args.join(' ')}` };
  };
  return { runner, calls, catalog: () => JSON.parse(rawCatalog) as { servers: Array<Record<string, unknown>>; [k: string]: unknown }, raw: () => rawCatalog };
}

describe('parseClusterUrl', () => {
  it('parses in-cluster urls and defaults the scheme port', () => {
    expect(parseClusterUrl('http://mcp-memory.korenet-copilot.svc.cluster.local/mcp')).toMatchObject({ service: 'mcp-memory', namespace: 'korenet-copilot', port: 80 });
    expect(parseClusterUrl('http://mcp-memory.korenet-copilot.svc.cluster.local:8080')).toMatchObject({ port: 8080 });
    expect(parseClusterUrl('https://mcp-memory.korenet.cloud/mcp')).toBeNull();
    expect(parseClusterUrl(42)).toBeNull();
  });

  it('rebuild keeps scheme, path and query and only swaps the port', () => {
    const t = parseClusterUrl('http://mcp-korepay.korenet-copilot.svc.cluster.local/readyz?x=1')!;
    expect(t.rebuild(8080)).toBe('http://mcp-korepay.korenet-copilot.svc.cluster.local:8080/readyz?x=1');
    expect(parseClusterUrl('http://a.b.svc.cluster.local')!.rebuild(8080)).toBe('http://a.b.svc.cluster.local:8080');
  });
});

describe('RB-MCP-CATALOG-PORT-REPAIR-001', () => {
  const cid = 'c0ffee00-0000-4000-8000-000000000001';

  it('dry run is the default and never patches', () => {
    const h = harness();
    const r = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['korepay', 'memory', 'presence']), h.runner);
    expect(r.status).toBe('COMPLETED');
    expect(JSON.parse(r.stdoutTail).mode).toBe('DRY_RUN');
    expect(h.calls.some((c) => c[2] === 'patch')).toBe(false);
    // dryRun: true is also honoured explicitly
    const r2 = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['korepay', 'memory', 'presence'], true), h.runner);
    expect(JSON.parse(r2.stdoutTail).mode).toBe('DRY_RUN');
  });

  it('dry run plans exactly the observed defect class and never patches', () => {
    const h = harness();
    const r = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['korepay', 'memory', 'presence']), h.runner);
    expect(r.status).toBe('COMPLETED');
    const out = JSON.parse(r.stdoutTail);
    expect(out.mode).toBe('DRY_RUN');
    expect(out.drift).toBe(false);
    expect(out.repair.map((x: { key: string }) => x.key).sort()).toEqual(['korepay', 'memory', 'presence']);
    expect(out.ok).toBe(1); // knowledge-graph already on 8080
    expect(out.serviceMissing).toEqual(['ghost']);
    expect(out.outOfScope).toEqual(['sentinel (default)']);
    expect(out.ambiguous).toEqual([{ key: 'multi', ports: [8080, 9090] }]);
    expect(h.calls.some((c) => c[2] === 'patch')).toBe(false);
  });

  it('refuses to apply when the live plan differs from the approved key set', () => {
    const h = harness();
    const before = h.raw();
    const r = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['memory'], false), h.runner);
    expect(r.status).toBe('FAILED');
    expect(r.stderrTail).toContain('planned repairs differ from approved expectedRepairs');
    expect(h.raw()).toBe(before);
  });

  it('applies port-only rewrites, preserves every other byte, and is idempotent', () => {
    const h = harness();
    const r = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['korepay', 'memory', 'presence'], false), h.runner);
    expect(r.status).toBe('COMPLETED');
    expect(JSON.parse(r.stdoutTail).mode).toBe('APPLIED');
    const after = h.catalog();
    expect(after['custom']).toEqual({ preserved: true });
    expect(after.servers).toHaveLength(126);
    const byKey = Object.fromEntries(after.servers.map((s) => [s['key'], s]));
    expect(byKey['memory']).toEqual({ key: 'memory', kind: 'Memory', defaultBaseUrl: 'http://mcp-memory.korenet-copilot.svc.cluster.local:8080/mcp', statusPath: '/readyz', tier: 'WriteGated', deployed: true, description: 'keep me' });
    expect(byKey['presence']!['defaultBaseUrl']).toBe('http://mcp-presence.korenet-copilot.svc.cluster.local:8080');
    expect(byKey['korepay']!['defaultBaseUrl']).toBe('http://mcp-korepay.korenet-copilot.svc.cluster.local:8080/readyz?x=1');
    // untouched classes
    expect(byKey['sentinel']!['defaultBaseUrl']).toBe('http://sentinel.default.svc.cluster.local');
    expect(byKey['ghost']!['defaultBaseUrl']).toBe('http://mcp-ghost.korenet-copilot.svc.cluster.local');
    expect(byKey['multi']!['defaultBaseUrl']).toBe('http://mcp-multi.korenet-copilot.svc.cluster.local');
    expect(byKey['runbook']!['defaultBaseUrl']).toBe('https://mcp-runbook-executor.korenet.cloud/mcp');

    const again = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['korepay', 'memory', 'presence'], false), h.runner);
    expect(again.status).toBe('COMPLETED');
    expect(JSON.parse(again.stdoutTail).mode).toBe('IDEMPOTENT');
  });

  it('fails closed and reports when the patch is rejected', () => {
    const h = harness(undefined, { failPatch: true });
    const before = h.raw();
    const r = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['korepay', 'memory', 'presence'], false), h.runner);
    expect(r.status).toBe('FAILED');
    expect(r.stderrTail).toContain('catalog patch failed');
    expect(h.raw()).toBe(before);
  });

  it('rejects the wrong runbookId and malformed parameters', () => {
    const h = harness();
    expect(dispatchMcpCatalogPortRepairRunbook(cid, 'RB-OTHER', parameters(['memory']), h.runner).status).toBe('FAILED');
    expect(dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, { ...parameters(['memory']), expectedRepairs: [] }, h.runner).stderrTail).toContain('expectedRepairs');
    expect(dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, { ...parameters(['memory']), namespace: 'default' }, h.runner).stderrTail).toContain('namespace must be');
    expect(dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, { ...parameters(['memory']), executionIntentObject: 'no' }, h.runner).stderrTail).toContain('executionIntentObject');
  });

  it('refuses a catalogue below the baseline floor', () => {
    const h = harness({ version: '2.0.0', servers: servers().slice(0, 50) });
    const r = dispatchMcpCatalogPortRepairRunbook(cid, MCP_CATALOG_PORT_REPAIR_RUNBOOK_ID, parameters(['memory']), h.runner);
    expect(r.status).toBe('FAILED');
    expect(r.stderrTail).toContain('at least 122 entries');
  });
});
