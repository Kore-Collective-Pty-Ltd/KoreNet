import {
  type CatalogHttpRunner,
  type CatalogKubectlRunner,
  dispatchMcpCatalogSyncRunbook,
  MCP_CATALOG_SYNC_RUNBOOK_ID,
} from './mcpCatalogSyncRunbook';

const desired = [
  { key: 'verification', kind: 'Mcp', baseUrlEnvVar: 'MCP_VERIFICATION_URL', defaultBaseUrl: 'https://mcp-verification.korenet.cloud/mcp', tier: 'Read', deployed: true, description: 'KoreNet Verification Suite MCP (read-only platform verification).' },
  { key: 'skills', kind: 'Mcp', baseUrlEnvVar: 'MCP_SKILLS_URL', defaultBaseUrl: 'https://mcp-skills.korenet.cloud/mcp', tier: 'WriteGated', deployed: true, description: 'Skills MCP (read catalog; authoring operations remain gated writes).' },
  { key: 'testing', kind: 'Mcp', baseUrlEnvVar: 'MCP_TESTING_URL', defaultBaseUrl: 'https://mcp-testing.korenet.cloud/mcp', tier: 'WriteGated', deployed: true, description: 'Testing MCP (read results; execution and result recording remain gated writes).' },
  { key: 'logicapps', kind: 'Mcp', baseUrlEnvVar: 'MCP_LOGICAPPS_URL', defaultBaseUrl: 'https://mcp-logicapps.korenet.cloud/mcp', tier: 'WriteGated', deployed: true, description: 'Azure Logic Apps MCP: subscription-wide read-only discovery (list/get/getRunHistory/getRun/listTriggers via Azure Resource Graph + ARM) plus triggerRun, a PNR-gated write. Associations: writes route through the same PNR preflight gate as fabric-proxy/koreoracle; many KoreNet Logic Apps (settlement callbacks, treasury dispatch, sentinel escalation) are the ARM-side counterpart of events fabric-proxy/eventbus already observe.' },
];

function parameters(): Record<string, unknown> {
  return {
    namespace: 'korenet-copilot',
    configMap: 'chat-gateway-mcp-hub',
    dataKey: 'mcp-hub.json',
    sourceCommit: '8c3d1e71de8444f1bf445ac96450870c63453f40',
    catalogRevision: 'logicapps-v1.1',
    minimumBaselineEntries: 122,
    preserveUnknownEntries: true,
    rollbackOnFailure: true,
    executionIntentObject: {
      reason: 'Reconcile the live MCP catalog without removing existing entries',
      requestedBy: 'bryan-maiden',
      target: 'configmap/korenet-copilot/chat-gateway-mcp-hub',
      movesMoney: false,
    },
  };
}

function baseline(): Record<string, unknown> {
  const servers: Array<Record<string, unknown>> = Array.from(
    { length: 119 },
    (_, index) => ({ key: `existing-${index}`, deployed: true }),
  );
  servers.push(...desired.slice(0, 3));
  return { version: '2.0.0', custom: { preserved: true }, servers };
}

function harness(initial = baseline()): {
  runner: CatalogKubectlRunner;
  catalog: () => Record<string, unknown>;
  calls: string[][];
  patches: string[];
} {
  let resourceVersion = 10;
  let rawCatalog = `${JSON.stringify(initial, null, 2)}\n`;
  const calls: string[][] = [];
  const patches: string[] = [];
  return {
    calls,
    patches,
    catalog: () => JSON.parse(rawCatalog) as Record<string, unknown>,
    runner: (args) => {
      calls.push(args);
      if (args.includes('get')) {
        return {
          status: 0,
          stdout: JSON.stringify({ metadata: { resourceVersion: String(resourceVersion) }, data: { 'mcp-hub.json': rawCatalog } }),
          stderr: '',
        };
      }
      if (args.includes('patch')) {
        const patch = JSON.parse(args.at(-1) ?? '{}') as { metadata?: { resourceVersion?: string }; data?: { 'mcp-hub.json'?: string } };
        if (patch.metadata?.resourceVersion !== String(resourceVersion)) return { status: 1, stdout: '', stderr: 'Conflict' };
        const next = patch.data?.['mcp-hub.json'];
        if (typeof next !== 'string') return { status: 1, stdout: '', stderr: 'missing catalog' };
        patches.push(next);
        rawCatalog = next;
        resourceVersion += 1;
        return { status: 0, stdout: 'patched', stderr: '' };
      }
      return { status: 1, stdout: '', stderr: 'unexpected kubectl call' };
    },
  };
}

function mounted(catalog: () => Record<string, unknown>): CatalogHttpRunner {
  return () => ({ status: 0, stdout: JSON.stringify(catalog()), stderr: '' });
}

test('additively adds Logic Apps and preserves all existing records', () => {
  const kube = harness();
  const result = dispatchMcpCatalogSyncRunbook(
    'corr-applied', MCP_CATALOG_SYNC_RUNBOOK_ID, parameters(), kube.runner, mounted(kube.catalog),
  );
  const catalog = kube.catalog() as { custom: unknown; servers: Array<Record<string, unknown>> };
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('APPLIED');
  expect(catalog.custom).toEqual({ preserved: true });
  expect(catalog.servers).toHaveLength(123);
  for (const entry of desired) expect(catalog.servers).toContainEqual(entry);
  expect(catalog.servers).toContainEqual({ key: 'existing-0', deployed: true });
});

test.each([
  ['namespace', { namespace: 'default' }],
  ['configMap', { configMap: 'other' }],
  ['dataKey', { dataKey: 'other.json' }],
  ['sourceCommit', { sourceCommit: '0'.repeat(40) }],
  ['catalogRevision', { catalogRevision: 'logicapps-v1.0' }],
  ['minimumBaselineEntries', { minimumBaselineEntries: 121 }],
  ['preserveUnknownEntries', { preserveUnknownEntries: false }],
  ['rollbackOnFailure', { rollbackOnFailure: false }],
  ['executionIntentObject', { executionIntentObject: null }],
])('rejects invalid %s before Kubernetes', (field, override) => {
  let calls = 0;
  const result = dispatchMcpCatalogSyncRunbook(
    'corr-invalid', MCP_CATALOG_SYNC_RUNBOOK_ID, { ...parameters(), ...override },
    () => { calls += 1; return { status: 0, stdout: '', stderr: '' }; },
    () => ({ status: 0, stdout: '', stderr: '' }),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain(String(field));
  expect(calls).toBe(0);
});

test('dry run reads only and does not patch', () => {
  const kube = harness();
  const result = dispatchMcpCatalogSyncRunbook(
    'corr-dry', MCP_CATALOG_SYNC_RUNBOOK_ID, { ...parameters(), dryRun: true }, kube.runner, mounted(kube.catalog),
  );
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(kube.patches).toHaveLength(0);
  expect(kube.calls).toHaveLength(1);
});

test('rejects a baseline below 122 entries without mutation', () => {
  const kube = harness({ servers: [{ key: 'verification', deployed: false }] });
  const result = dispatchMcpCatalogSyncRunbook(
    'corr-small', MCP_CATALOG_SYNC_RUNBOOK_ID, parameters(), kube.runner, mounted(kube.catalog),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('at least 122');
  expect(kube.patches).toHaveLength(0);
});

test('rejects duplicate keys without mutation', () => {
  const catalog = baseline() as { servers: Array<Record<string, unknown>> };
  catalog.servers.push({ key: 'existing-0' });
  const kube = harness(catalog);
  const result = dispatchMcpCatalogSyncRunbook(
    'corr-duplicate', MCP_CATALOG_SYNC_RUNBOOK_ID, parameters(), kube.runner, mounted(kube.catalog),
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('duplicate');
  expect(kube.patches).toHaveLength(0);
});

test('restores the byte-exact original catalog when chat gateway verification fails', () => {
  const original = baseline();
  const originalRaw = `${JSON.stringify(original, null, 2)}\n`;
  const kube = harness(original);
  const result = dispatchMcpCatalogSyncRunbook(
    'corr-rollback', MCP_CATALOG_SYNC_RUNBOOK_ID, parameters(), kube.runner,
    () => ({ status: 1, stdout: '', stderr: 'unreachable' }),
    () => undefined,
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('rollback restored the exact original catalog');
  expect(kube.patches).toHaveLength(2);
  expect(kube.patches[1]).toBe(originalRaw);
});

test('is idempotent when all desired entries are already present', () => {
  const original = baseline() as { servers: Array<Record<string, unknown>> };
  const desiredKeys = new Set(desired.map((server) => server.key));
  original.servers = original.servers.filter((server) => !desiredKeys.has(String(server.key)));
  original.servers.push(...desired);
  const kube = harness(original);
  const result = dispatchMcpCatalogSyncRunbook(
    'corr-idempotent', MCP_CATALOG_SYNC_RUNBOOK_ID, parameters(), kube.runner, mounted(kube.catalog),
  );
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('IDEMPOTENT');
  expect(kube.patches).toHaveLength(0);
});
