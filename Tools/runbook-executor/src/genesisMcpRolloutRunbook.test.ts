import {
  GENESIS_TARGET,
  MCP_GENESIS_ROLLOUT_RUNBOOK_ID,
  parseGenesisRolloutParameters,
  dispatchGenesisMcpRolloutRunbook,
  genesisEvidenceHash,
  type GenesisRolloutPorts,
} from './genesisMcpRolloutRunbook';
import { createHash } from 'node:crypto';
import { genesisEdgeFetch, isRoutableGenesisPodIp, verifyGenesisOwnedPods, verifyGenesisReadiness, verifyGenesisProtocol } from './genesisMcpRolloutProbe';
import express from 'express';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import type { CallToolResult } from '@modelcontextprotocol/sdk/types.js';
import { z } from 'zod';
import { readFileSync, mkdtempSync, writeFileSync, unlinkSync, rmdirSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { tmpdir } from 'node:os';
import { Readable } from 'node:stream';
import { ContainerRegistryContentClient } from '@azure/container-registry';
import { parse as parseYaml } from 'yaml';
import { pack } from 'tar-stream';
import { gzipSync } from 'node:zlib';
import { parseGenesisImageReference, runtimeHashInLayer, verifyGenesisBuildEvidence, type GenesisBuildReader } from './genesisMcpBuildEvidence';

const correlationId = '9669d0b2-aaec-41d6-834c-69dbce790c47';
type GenesisRepository = 'genesis' | 'mcp/genesis';
const parameters = (repository: GenesisRepository = 'mcp/genesis', rollbackRepository: GenesisRepository = repository) => ({
  image: `korenetsacr.azurecr.io/${repository}@sha256:${'a'.repeat(64)}`,
  rollbackImage: `korenetsacr.azurecr.io/${rollbackRepository}@sha256:${'b'.repeat(64)}`,
  sourceCommit: 'c'.repeat(40),
  expectedSnapshotSha256: 'd'.repeat(64),
  buildEvidenceSha256: 'e'.repeat(64),
  rollbackEvidenceSha256: 'f'.repeat(64),
  correlationId,
  rollbackOnFailure: true,
  execute: false,
  executionIntentObject: {
    requestedAction: 'ROLLOUT_MCP_GENESIS', movesMoney: false, genesisActivation: false,
  },
});

describe('Genesis scoped rollout parameters', () => {
  const tlsEnv = ['GENESIS_ROLLOUT_CLIENT_CERT_FILE', 'GENESIS_ROLLOUT_CLIENT_KEY_FILE', 'GENESIS_ROLLOUT_CA_FILE'] as const;
  const withTlsEnv = (values: Partial<Record<typeof tlsEnv[number], string>>, run: () => void) => {
    const original = Object.fromEntries(tlsEnv.map(name => [name, process.env[name]]));
    for (const name of tlsEnv) { if (values[name] !== undefined) process.env[name] = values[name]; else delete process.env[name]; }
    try { run(); } finally {
      for (const name of tlsEnv) { if (original[name] !== undefined) process.env[name] = original[name]; else delete process.env[name]; }
    }
  };
  const withTlsEnvAsync = async (values: Partial<Record<typeof tlsEnv[number], string>>, run: () => Promise<void>) => {
    let pending!: Promise<void>;
    withTlsEnv(values, () => { pending = run(); });
    await pending;
  };
  test('authenticates the public edge with system trust and never a half-configured client identity', () => {
    withTlsEnv({}, () => expect(() => genesisEdgeFetch()).not.toThrow());
    withTlsEnv({ GENESIS_ROLLOUT_CLIENT_CERT_FILE: '/nonexistent/cert.pem' },
      () => expect(() => genesisEdgeFetch()).toThrow('must be supplied together'));
    withTlsEnv({ GENESIS_ROLLOUT_CLIENT_KEY_FILE: '/nonexistent/key.pem' },
      () => expect(() => genesisEdgeFetch()).toThrow('must be supplied together'));
  });
  test('refuses probe URLs outside the fixed Genesis origin and paths', async () => {
    await withTlsEnvAsync({}, async () => {
      const http = genesisEdgeFetch();
      for (const url of ['https://mcp-genesis.korenet.cloud/admin', 'https://mcp-genesis.korenet.cloud/mcp?x=1',
        'https://other.korenet.cloud/mcp', 'https://user@mcp-genesis.korenet.cloud/mcp']) {
        await expect(http(url)).rejects.toThrow('URL is fixed');
      }
    });
  });
  test.each(['127.0.0.1', '0.0.0.0', '169.254.10.1', '224.0.0.1', '::1', '10.224.11', 'mcp-genesis.korenet.cloud'])(
    'rejects non-routable or malformed pod address %s', ip => {
      expect(isRoutableGenesisPodIp(ip)).toBe(false);
    });
  test('addresses only distinct owned replicas by API-server pod IP', async () => {
    expect(isRoutableGenesisPodIp('10.224.11.90')).toBe(true);
    await expect(verifyGenesisOwnedPods([], correlationId)).rejects.toThrow('pod endpoint');
    await expect(verifyGenesisOwnedPods([{ name: 'other-pod', ip: '10.224.11.90' }], correlationId)).rejects.toThrow('pod endpoint');
    await expect(verifyGenesisOwnedPods([{ name: 'mcp-genesis-a', ip: '127.0.0.1' }], correlationId)).rejects.toThrow('pod endpoint');
    await expect(verifyGenesisOwnedPods([
      { name: 'mcp-genesis-a', ip: '10.224.11.90' }, { name: 'mcp-genesis-b', ip: '10.224.11.90' },
    ], correlationId)).rejects.toThrow('pod endpoint');
  });

  test('does not accept a generic health banner as Genesis readiness', async () => {
    const http = jest.fn(async () => new Response(JSON.stringify({ status: 'healthy' }), { status: 200 }));
    await expect(verifyGenesisReadiness(http)).rejects.toThrow('identity mismatch');
  });
  test('pins the target and accepts a bound non-financial dry run', () => {
    expect(GENESIS_TARGET).toMatchObject({ context: 'akskoreneet', namespace: 'korenet-copilot', deployment: 'mcp-genesis' });
    expect(parseGenesisRolloutParameters(correlationId, MCP_GENESIS_ROLLOUT_RUNBOOK_ID, parameters()).execute).toBe(false);
  });

  test.each([
    ['genesis', 'genesis'],
    ['mcp/genesis', 'mcp/genesis'],
    ['genesis', 'mcp/genesis'],
    ['mcp/genesis', 'genesis'],
  ] as const)('accepts only the reviewed target/rollback repositories: %s / %s', (candidate, rollback) => {
    const parsed = parseGenesisRolloutParameters(correlationId, MCP_GENESIS_ROLLOUT_RUNBOOK_ID, parameters(candidate, rollback));
    expect(parsed.image).toContain(`/${candidate}@sha256:`);
    expect(parsed.rollbackImage).toContain(`/${rollback}@sha256:`);
    expect(parsed.execute).toBe(false);
    expect(GENESIS_TARGET.namespace).toBe('korenet-copilot');
    expect(GENESIS_TARGET.deployment).toBe('mcp-genesis');
  });

  test.each([
    'korenetsacr.azurecr.io/genesis:latest',
    `korenetsacr.azurecr.io/genesis:tag@sha256:${'a'.repeat(64)}`,
    `korenetsacr.azurecr.io/other/genesis@sha256:${'a'.repeat(64)}`,
    `korenetsacr.azurecr.io/genesis-extra@sha256:${'a'.repeat(64)}`,
    `other.azurecr.io/genesis@sha256:${'a'.repeat(64)}`,
    `korenetsacr.azurecr.io/genesis@sha256:${'A'.repeat(64)}`,
    `korenetsacr.azurecr.io/genesis@sha256:${'a'.repeat(63)}`,
    `https://korenetsacr.azurecr.io/genesis@sha256:${'a'.repeat(64)}`,
  ])('rejects an unapproved or mutable image on both sides: %s', image => {
    for (const field of ['image', 'rollbackImage']) {
      expect(() => parseGenesisRolloutParameters(correlationId, MCP_GENESIS_ROLLOUT_RUNBOOK_ID,
        { ...parameters(), [field]: image })).toThrow();
    }
  });

  test.each([
    { namespace: 'default' }, { deployment: 'mcp-other' }, { context: 'other' },
    { image: 'korenetsacr.azurecr.io/mcp/genesis:latest' },
    { rollbackImage: `korenetsacr.azurecr.io/mcp/other@sha256:${'b'.repeat(64)}` },
    { sourceCommit: 'main' }, { rollbackOnFailure: false }, { execute: 'true' },
    { expectedSnapshotSha256: '' }, { buildEvidenceSha256: '' }, { rollbackEvidenceSha256: '' },
    { correlationId: '4fdf3404-ef9b-4bdc-a8d2-e73aa5b304ea' },
    { executionIntentObject: { requestedAction: 'ROLLOUT_MCP_GENESIS', movesMoney: false, genesisActivation: true } },
  ])('rejects an invalid request: %j', overrides => {
    expect(() => parseGenesisRolloutParameters(correlationId, MCP_GENESIS_ROLLOUT_RUNBOOK_ID, { ...parameters(), ...overrides })).toThrow();
  });

  test('rejects identical images and a different runbook', () => {
    const request = parameters();
    expect(() => parseGenesisRolloutParameters(correlationId, MCP_GENESIS_ROLLOUT_RUNBOOK_ID, { ...request, image: request.rollbackImage })).toThrow();
    expect(() => parseGenesisRolloutParameters(correlationId, 'other', request)).toThrow();
  });
});

function harness(repository: GenesisRepository = 'mcp/genesis', rollbackRepository: GenesisRepository = repository) {
  const request = { ...parameters(repository, rollbackRepository), execute: true };
  const now = Date.parse('2026-09-24T01:00:00Z');
  const deployment = {
    metadata: { name: 'mcp-genesis', uid: 'deployment-uid', resourceVersion: '1', generation: 1 },
    spec: { replicas: 2, template: { spec: { containers: [{ name: 'mcp-genesis', image: request.rollbackImage }] } } },
    status: { observedGeneration: 1, replicas: 2, readyReplicas: 2, updatedReplicas: 2, availableReplicas: 2 },
  };
  const pods = () => [1, 2].map(number => ({
    metadata: { name: `mcp-genesis-pod-${number}`, uid: `pod-${number}`, resourceVersion: '1',
      ownerReferences: [{ kind: 'ReplicaSet', uid: 'replicaset-uid', controller: true }] },
    status: { phase: 'Running', podIP: `10.224.0.${number}`, conditions: [{ type: 'Ready', status: 'True' }], containerStatuses: [{
      name: 'mcp-genesis', ready: true, imageID: `docker-pullable://${deployment.spec.template.spec.containers[0]!.image}`,
    }] },
  }));
  const documents = new Map<string, Buffer>();
  const store = (document: unknown) => {
    const raw = Buffer.from(JSON.stringify(document));
    const digest = createHash('sha256').update(raw).digest('hex');
    documents.set(digest, raw);
    return digest;
  };
  const snapshot = { observedAt: new Date(now).toISOString(), deployment: structuredClone(deployment), pods: pods() };
  request.expectedSnapshotSha256 = genesisEvidenceHash(snapshot);
  request.rollbackEvidenceSha256 = store(snapshot);
  request.buildEvidenceSha256 = store({ image: request.image, sourceCommit: request.sourceCommit,
    sourceTree: 'e'.repeat(40), runtimeSha256: 'f'.repeat(64), workflowRunId: '123' });
  const command = jest.fn((program: string, args: string[]) => {
    expect(program).toBe('kubectl');
    expect(args.slice(0, 4)).toEqual(['--context', 'akskoreneet', '-n', 'korenet-copilot']);
    const action = args.slice(4);
    if (action[0] === 'get' && action[1] === 'deployment') return JSON.stringify(deployment);
    if (action[0] === 'get' && action[1] === 'replicasets') return JSON.stringify({ items: [{ metadata: {
      name: 'mcp-genesis-rs', uid: 'replicaset-uid', resourceVersion: '1',
      ownerReferences: [{ kind: 'Deployment', uid: deployment.metadata.uid, controller: true }],
    } }] });
    if (action[0] === 'get' && action[1] === 'pods') return JSON.stringify({ items: pods() });
    if (action[0] === 'patch') {
      expect(action.slice(0, 3)).toEqual(['patch', 'deployment', 'mcp-genesis']);
      const patch = JSON.parse(action[action.indexOf('--patch') + 1]!) as Array<{ op: string; path: string; value: unknown }>;
      expect(patch.slice(0, 3)).toEqual([
        { op: 'test', path: '/metadata/uid', value: deployment.metadata.uid },
        { op: 'test', path: '/metadata/resourceVersion', value: deployment.metadata.resourceVersion },
        { op: 'test', path: '/spec', value: deployment.spec },
      ]);
      expect(patch[3]!.path).toBe('/spec/template/spec/containers/0/image');
      if (!action.includes('--dry-run=server')) deployment.spec.template.spec.containers[0]!.image = patch[3]!.value as string;
      return '';
    }
    if (action[0] === 'rollout') return '';
    throw new Error('Unexpected command');
  });
  const readiness = jest.fn(async () => undefined);
  const protocol = jest.fn(async () => undefined);
  const verifyBuild = jest.fn(async () => undefined);
  const ports: GenesisRolloutPorts = { command, verifyBuild, evidence: digest => documents.get(digest)!, readiness, protocol, now: () => now };
  const execute = (overrides: Record<string, unknown> = {}) => dispatchGenesisMcpRolloutRunbook(correlationId, MCP_GENESIS_ROLLOUT_RUNBOOK_ID, { ...request, ...overrides }, ports);
  const writes = () => command.mock.calls.filter(([program, args]) => program === 'kubectl' && args.includes('patch') && !args.includes('--dry-run=server'));
  return { request, ports, command, verifyBuild, readiness, protocol, deployment, execute, writes, documents, store, snapshot };
}

describe('Genesis snapshot-bound execution', () => {
  test.each(['source tree', 'workflow', 'runtime hash'])('rejects invalid %s build evidence before mutation', async reason => {
    const state = harness();
    state.verifyBuild.mockRejectedValue(new Error(`Invalid ${reason}`));
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'NOT_ATTEMPTED' });
    expect(state.writes()).toHaveLength(0);
  });

  test('rejects corrupted evidence bytes', async () => {
    const state = harness();
    state.documents.set(state.request.buildEvidenceSha256, Buffer.from('{}'));
    expect((await state.execute()).stderrTail).toContain('evidence hash mismatch');
    expect(state.writes()).toHaveLength(0);
  });

  test('stops when the server-side dry-run is denied', async () => {
    const state = harness();
    const original = state.command.getMockImplementation()!;
    state.command.mockImplementation((program, args) => { if (args.includes('--dry-run=server')) throw new Error('Dry-run denied'); return original(program, args); });
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'NOT_ATTEMPTED' });
    expect(state.writes()).toHaveLength(0);
  });

  test('ignores unrelated pods without container statuses', async () => {
    const state = harness();
    const original = state.command.getMockImplementation()!;
    state.command.mockImplementation((program, args) => {
      const output = original(program, args);
      if (program === 'kubectl' && args.includes('pods')) {
        const document = JSON.parse(output);
        document.items.push({ metadata: { name: 'unrelated-pending', uid: 'unrelated', resourceVersion: '1' } });
        return JSON.stringify(document);
      }
      return output;
    });
    expect(await state.execute()).toMatchObject({ status: 'COMPLETED' });
  });

  test('reports failed rollback when recovery readiness fails', async () => {
    const state = harness();
    state.readiness.mockResolvedValueOnce(undefined).mockRejectedValue(new Error('Not ready'));
    const result = await state.execute();
    expect(result).toMatchObject({ status: 'FAILED', rollback: 'FAILED' });
    expect(JSON.parse(result.stdoutTail).severity).toBe('CRITICAL');
  });

  test('does not report success when the target changes during successful probes', async () => {
    const state = harness();
    state.protocol.mockImplementation(async () => { state.deployment.spec.replicas = 3; });
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'FAILED' });
    expect(state.writes()).toHaveLength(1);
  });

  test('restores the baseline after a rollout timeout', async () => {
    const state = harness();
    const original = state.command.getMockImplementation()!;
    let timedOut = false;
    state.command.mockImplementation((program, args) => {
      if (!timedOut && program === 'kubectl' && args.includes('rollout')) { timedOut = true; throw new Error('Rollout timeout'); }
      return original(program, args);
    });
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
  });

  test('dry-run validates evidence and server-side patch without mutation', async () => {
    const state = harness();
    expect(await state.execute({ execute: false })).toMatchObject({ status: 'COMPLETED' });
    expect(state.writes()).toHaveLength(0);
    expect(state.protocol).not.toHaveBeenCalled();
  });

  test('accepts signed raw Kubernetes fields without silently dropping them', async () => {
    const state = harness();
    const snapshot = {
      ...state.snapshot,
      deployment: { ...state.snapshot.deployment, apiVersion: 'apps/v1', kind: 'Deployment' },
      pods: state.snapshot.pods.map(pod => ({ ...pod, apiVersion: 'v1', kind: 'Pod' })),
    };
    expect(await state.execute({
      rollbackEvidenceSha256: state.store(snapshot), expectedSnapshotSha256: genesisEvidenceHash(snapshot),
    })).toMatchObject({ status: 'COMPLETED' });
  });

  test('rolls only the fixed image and verifies both owned pods', async () => {
    const state = harness();
    expect(await state.execute()).toMatchObject({ status: 'COMPLETED' });
    expect(state.writes()).toHaveLength(1);
    expect(state.protocol).toHaveBeenCalledWith(correlationId, [
      { name: 'mcp-genesis-pod-1', ip: '10.224.0.1' }, { name: 'mcp-genesis-pod-2', ip: '10.224.0.2' },
    ]);
    expect(state.deployment.spec.template.spec.containers[0]!.image).toBe(state.request.image);
  });

  test.each([
    ['genesis', 'genesis'],
    ['mcp/genesis', 'mcp/genesis'],
    ['genesis', 'mcp/genesis'],
    ['mcp/genesis', 'genesis'],
  ] as const)('keeps scoped rollout and pod checks working for %s with rollback %s', async (candidate, rollback) => {
    const state = harness(candidate, rollback);
    expect(await state.execute()).toMatchObject({ status: 'COMPLETED' });
    expect(state.writes()).toHaveLength(1);
    expect(state.deployment.spec.template.spec.containers[0]!.image).toBe(state.request.image);
    expect(state.protocol).toHaveBeenCalledTimes(1);
  });

  test('restores the exact legacy-repository rollback after a genesis candidate probe fails', async () => {
    const state = harness('genesis', 'mcp/genesis');
    state.protocol.mockRejectedValue(new Error('Protocol verification failed'));
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
    expect(state.deployment.spec.template.spec.containers[0]!.image).toBe(state.request.rollbackImage);
    expect(state.writes()).toHaveLength(2);
  });

  test.each(['expectedSnapshotSha256', 'buildEvidenceSha256', 'rollbackEvidenceSha256'])('rejects unbound %s before mutation', async key => {
    const state = harness();
    expect(await state.execute({ [key]: '0'.repeat(64) })).toMatchObject({ status: 'FAILED', rollback: 'NOT_ATTEMPTED' });
    expect(state.writes()).toHaveLength(0);
  });

  test('rejects stale approval snapshots', async () => {
    const state = harness();
    state.ports.now = () => Date.parse(state.snapshot.observedAt) + 300_001;
    expect((await state.execute()).stderrTail).toContain('stale or drifted');
    expect(state.writes()).toHaveLength(0);
  });

  test('rejects changed baseline UID or spec', async () => {
    const state = harness();
    state.deployment.metadata.uid = 'replacement-uid';
    expect(await state.execute()).toMatchObject({ status: 'FAILED' });
    expect(state.writes()).toHaveLength(0);
  });

  test('rolls back when MCP protocol verification fails', async () => {
    const state = harness();
    state.protocol.mockRejectedValue(new Error('Session not found'));
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
    expect(state.writes()).toHaveLength(2);
    expect(state.deployment.spec.template.spec.containers[0]!.image).toBe(state.request.rollbackImage);
  });

  test('does not overwrite a concurrent change during rollback', async () => {
    const state = harness();
    state.protocol.mockImplementation(async () => { state.deployment.spec.replicas = 3; throw new Error('Concurrent change'); });
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'FAILED' });
    expect(state.writes()).toHaveLength(1);
    expect(state.deployment.spec.replicas).toBe(3);
  });

  test('recovers an ambiguous image patch without retrying the candidate', async () => {
    const state = harness();
    const original = state.command.getMockImplementation()!;
    let interrupted = false;
    state.command.mockImplementation((program, args) => {
      const output = original(program, args);
      if (!interrupted && program === 'kubectl' && args.includes('patch') && !args.includes('--dry-run=server')) {
        interrupted = true;
        throw new Error('Connection lost after patch');
      }
      return output;
    });
    expect(await state.execute()).toMatchObject({ status: 'FAILED', rollback: 'VERIFIED' });
    expect(state.writes()).toHaveLength(2);
  });

  test('rejects one wrong owned pod digest', async () => {
    const state = harness();
    const original = state.command.getMockImplementation()!;
    state.command.mockImplementation((program, args) => {
      const output = original(program, args);
      if (program === 'kubectl' && args.includes('pods')) {
        const document = JSON.parse(output);
        document.items[1].status.containerStatuses[0].imageID = state.request.image;
        return JSON.stringify(document);
      }
      return output;
    });
    expect(await state.execute()).toMatchObject({ status: 'FAILED' });
    expect(state.writes()).toHaveLength(0);
  });
});

describe('Genesis daemonless build verification', () => {
  const digest = (value: Buffer) => createHash('sha256').update(value).digest('hex');
  async function layer(entries: Array<{ name: string; value: string; type?: 'file' | 'symlink' }>) {
    const archive = pack();
    const chunks: Buffer[] = [];
    const collected = (async () => {
      for await (const chunk of archive) {
        if (!Buffer.isBuffer(chunk)) throw new Error('Invalid test archive chunk');
        chunks.push(chunk);
      }
    })();
    for (const entry of entries) archive.entry({ name: entry.name, type: entry.type ?? 'file', ...(entry.type === 'symlink' ? { linkname: '/elsewhere' } : {}) }, entry.value);
    archive.finalize();
    await collected;
    return gzipSync(Buffer.concat(chunks));
  }

  async function buildHarness(repository: GenesisRepository = 'mcp/genesis') {
    const runtime = Buffer.from('verified runtime fixture');
    const blob = await layer([{ name: 'app/dist/index.js', value: runtime.toString() }]);
    const manifest = Buffer.from(JSON.stringify({ schemaVersion: 2, layers: [{ digest: `sha256:${digest(blob)}`, size: blob.length, mediaType: 'application/vnd.oci.image.layer.v1.tar+gzip' }] }));
    const build = { image: `korenetsacr.azurecr.io/${repository}@sha256:${digest(manifest)}`, sourceCommit: 'a'.repeat(40), sourceTree: 'b'.repeat(40), runtimeSha256: digest(runtime), workflowRunId: '123' };
    const github = jest.fn(async (path: string): Promise<unknown> => {
      if (path === 'actions/runs/123') return { head_sha: build.sourceCommit, status: 'completed', conclusion: 'success', path: '.github/workflows/genesis-block07-canonical-ci.yml' };
      if (path === `git/commits/${build.sourceCommit}`) return { sha: build.sourceCommit, tree: { sha: 'c'.repeat(40) } };
      if (path === `git/trees/${'c'.repeat(40)}`) return { truncated: false, tree: [{ path: 'Tools', type: 'tree', sha: 'd'.repeat(40) }] };
      if (path === `git/trees/${'d'.repeat(40)}`) return { truncated: false, tree: [{ path: 'mcp-genesis-server', type: 'tree', sha: build.sourceTree }] };
      throw new Error('Unexpected source read');
    });
    const ports: GenesisBuildReader = { github, manifest: jest.fn(async () => manifest), blob: jest.fn(async () => blob) };
    return { build, ports, github, blob, manifest };
  }

  test('checks GitHub provenance and hashes actual OCI runtime bytes without executing them', async () => {
    const state = await buildHarness();
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).resolves.toBeUndefined();
    expect(state.github).toHaveBeenCalledTimes(4);
  });

  test.each(['genesis', 'mcp/genesis'] as const)('verifies immutable build evidence for the approved %s repository', async repository => {
    const state = await buildHarness(repository);
    expect(parseGenesisImageReference(state.build.image)).toEqual({
      repository, digest: `sha256:${digest(state.manifest)}`,
    });
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).resolves.toBeUndefined();
    expect(state.ports.manifest).toHaveBeenCalledWith(`sha256:${digest(state.manifest)}`);
    expect(state.github).toHaveBeenCalledTimes(4);
  });

  test.each(['genesis', 'mcp/genesis'] as const)('routes real ACR client reads only to the declared %s repository', async repository => {
    const state = await buildHarness(repository);
    const directory = mkdtempSync(join(tmpdir(), 'genesis-repository-test-'));
    const tokenPath = join(directory, 'offline-token');
    const previous = process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'];
    const repositoriesRead: string[] = [];
    try {
      writeFileSync(tokenPath, 'offline-test-token-not-a-real-credential', { mode: 0o600 });
      process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'] = tokenPath;
      jest.spyOn(globalThis, 'fetch').mockImplementation(async input => {
        const prefix = 'https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/';
        const url = String(input);
        if (!url.startsWith(prefix)) throw new Error('Unexpected network request in offline repository test');
        return new Response(JSON.stringify(await state.github(url.slice(prefix.length))), { status: 200 });
      });
      jest.spyOn(ContainerRegistryContentClient.prototype, 'getManifest')
        .mockImplementation(async function (this: ContainerRegistryContentClient, requestedDigest) {
          repositoriesRead.push(this.repositoryName);
          expect(this.endpoint).toBe('https://korenetsacr.azurecr.io');
          expect(requestedDigest).toBe(`sha256:${digest(state.manifest)}`);
          return {
            digest: requestedDigest, mediaType: 'application/vnd.oci.image.manifest.v1+json',
            content: state.manifest, manifest: JSON.parse(state.manifest.toString('utf8')),
          };
        });
      jest.spyOn(ContainerRegistryContentClient.prototype, 'downloadBlob')
        .mockImplementation(async function (this: ContainerRegistryContentClient, requestedDigest) {
          repositoriesRead.push(this.repositoryName);
          expect(requestedDigest).toBe(`sha256:${digest(state.blob)}`);
          return { digest: requestedDigest, content: Readable.from(state.blob) };
        });
      await expect(verifyGenesisBuildEvidence(state.build)).resolves.toBeUndefined();
      expect(repositoriesRead).toEqual([repository, repository]);
    } finally {
      jest.restoreAllMocks();
      if (previous === undefined) delete process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'];
      else process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'] = previous;
      unlinkSync(tokenPath);
      rmdirSync(directory);
    }
  });

  test.each([
    `korenetsacr.azurecr.io/other@sha256:${'a'.repeat(64)}`,
    `other.azurecr.io/genesis@sha256:${'a'.repeat(64)}`,
    'korenetsacr.azurecr.io/genesis:latest',
  ])('rejects an unapproved build image before any source or registry read: %s', async image => {
    const state = await buildHarness();
    state.build.image = image;
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow();
    expect(state.github).not.toHaveBeenCalled();
    expect(state.ports.manifest).not.toHaveBeenCalled();
    expect(state.ports.blob).not.toHaveBeenCalled();
  });

  type PlatformDescriptor = {
    digest: string; size: number; mediaType: string;
    platform: { os: string; architecture: string; variant?: string };
  };
  async function indexedHarness(
    modify: (entries: PlatformDescriptor[]) => PlatformDescriptor[] = entries => entries,
    indexType = 'application/vnd.oci.image.index.v1+json',
    childOverride?: Buffer,
  ) {
    const state = await buildHarness('genesis');
    const child = childOverride ?? state.manifest;
    const childDigest = `sha256:${digest(child)}`;
    const index = Buffer.from(JSON.stringify({
      schemaVersion: 2, mediaType: indexType,
      manifests: modify([{
        digest: childDigest, size: child.length,
        mediaType: 'application/vnd.oci.image.manifest.v1+json',
        platform: { os: 'linux', architecture: 'amd64' },
      }]),
    }));
    const indexDigest = `sha256:${digest(index)}`;
    const ports: GenesisBuildReader = {
      ...state.ports,
      manifest: jest.fn(async requested => {
        if (requested === indexDigest) return index;
        if (requested === childDigest) return child;
        throw new Error('Unexpected platform manifest request');
      }),
    };
    return { ...state, child, index, indexDigest, childDigest, ports,
      build: { ...state.build, image: `korenetsacr.azurecr.io/genesis@${indexDigest}` } };
  }

  test.each(['application/vnd.oci.image.index.v1+json',
    'application/vnd.docker.distribution.manifest.list.v2+json'])(
    'verifies the uniquely selected linux/amd64 runtime through %s', async indexType => {
      const state = await indexedHarness(entries => [
        { ...entries[0], platform: { os: 'linux', architecture: 'arm64' } }, ...entries,
      ], indexType);
      await expect(verifyGenesisBuildEvidence(state.build, state.ports)).resolves.toBeUndefined();
      expect(state.ports.manifest).toHaveBeenNthCalledWith(1, state.indexDigest);
      expect(state.ports.manifest).toHaveBeenNthCalledWith(2, state.childDigest);
      expect(state.ports.blob).toHaveBeenCalledTimes(1);
    });

  test.each([
    { name: 'no platform', modify: () => [] },
    { name: 'wrong operating system', modify: (entries: PlatformDescriptor[]) =>
      entries.map(entry => ({ ...entry, platform: { os: 'windows', architecture: 'amd64' } })) },
    { name: 'ambiguous platform', modify: (entries: PlatformDescriptor[]) => [...entries, ...entries] },
    { name: 'excessive index', modify: (entries: PlatformDescriptor[]) => Array.from({ length: 17 }, () => entries[0]) },
  ])('rejects $name indexes before inspecting runtime layers', async ({ modify }) => {
    const state = await indexedHarness(modify);
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow();
    expect(state.ports.blob).not.toHaveBeenCalled();
  });

  test('rejects a tampered platform manifest even when the index digest is valid', async () => {
    const state = await indexedHarness();
    state.ports.manifest = jest.fn(async requested =>
      requested === state.indexDigest ? state.index : Buffer.from('tampered'));
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow('digest or size mismatch');
    expect(state.ports.blob).not.toHaveBeenCalled();
  });

  test('rejects a wrong platform descriptor size even when its digest is valid', async () => {
    const state = await indexedHarness(entries => entries.map(entry => ({ ...entry, size: entry.size + 1 })));
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow('digest or size mismatch');
    expect(state.ports.blob).not.toHaveBeenCalled();
  });

  test('rejects nested indexes instead of following an unbounded manifest chain', async () => {
    const nested = Buffer.from(JSON.stringify({
      schemaVersion: 2, mediaType: 'application/vnd.oci.image.index.v1+json', manifests: [],
    }));
    const state = await indexedHarness(entries => entries, undefined, nested);
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow('Nested Genesis');
    expect(state.ports.blob).not.toHaveBeenCalled();
  });

  test.each(['genesis', 'mcp/genesis'] as const)('verifies immutable build evidence for the approved %s repository', async repository => {
    const state = await buildHarness(repository);
    expect(parseGenesisImageReference(state.build.image)).toEqual({
      repository, digest: `sha256:${digest(state.manifest)}`,
    });
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).resolves.toBeUndefined();
    expect(state.ports.manifest).toHaveBeenCalledWith(`sha256:${digest(state.manifest)}`);
    expect(state.github).toHaveBeenCalledTimes(4);
  });

  test.each(['genesis', 'mcp/genesis'] as const)('routes real ACR client reads only to the declared %s repository', async repository => {
    const state = await buildHarness(repository);
    const directory = mkdtempSync(join(tmpdir(), 'genesis-repository-test-'));
    const tokenPath = join(directory, 'offline-token');
    const previous = process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'];
    const repositoriesRead: string[] = [];
    try {
      writeFileSync(tokenPath, 'offline-test-token-not-a-real-credential', { mode: 0o600 });
      process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'] = tokenPath;
      jest.spyOn(globalThis, 'fetch').mockImplementation(async input => {
        const prefix = 'https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/';
        const url = String(input);
        if (!url.startsWith(prefix)) throw new Error('Unexpected network request in offline repository test');
        return new Response(JSON.stringify(await state.github(url.slice(prefix.length))), { status: 200 });
      });
      jest.spyOn(ContainerRegistryContentClient.prototype, 'getManifest')
        .mockImplementation(async function (this: ContainerRegistryContentClient, requestedDigest) {
          repositoriesRead.push(this.repositoryName);
          expect(this.endpoint).toBe('https://korenetsacr.azurecr.io');
          expect(requestedDigest).toBe(`sha256:${digest(state.manifest)}`);
          return {
            digest: requestedDigest, mediaType: 'application/vnd.oci.image.manifest.v1+json',
            content: state.manifest, manifest: JSON.parse(state.manifest.toString('utf8')),
          };
        });
      jest.spyOn(ContainerRegistryContentClient.prototype, 'downloadBlob')
        .mockImplementation(async function (this: ContainerRegistryContentClient, requestedDigest) {
          repositoriesRead.push(this.repositoryName);
          expect(requestedDigest).toBe(`sha256:${digest(state.blob)}`);
          return { digest: requestedDigest, content: Readable.from(state.blob) };
        });
      await expect(verifyGenesisBuildEvidence(state.build)).resolves.toBeUndefined();
      expect(repositoriesRead).toEqual([repository, repository]);
    } finally {
      jest.restoreAllMocks();
      if (previous === undefined) delete process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'];
      else process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'] = previous;
      unlinkSync(tokenPath);
      rmdirSync(directory);
    }
  });

  test.each([
    `korenetsacr.azurecr.io/other@sha256:${'a'.repeat(64)}`,
    `other.azurecr.io/genesis@sha256:${'a'.repeat(64)}`,
    'korenetsacr.azurecr.io/genesis:latest',
  ])('rejects an unapproved build image before any source or registry read: %s', async image => {
    const state = await buildHarness();
    state.build.image = image;
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow();
    expect(state.github).not.toHaveBeenCalled();
    expect(state.ports.manifest).not.toHaveBeenCalled();
    expect(state.ports.blob).not.toHaveBeenCalled();
  });

  test.each(['manifest', 'blob'] as const)('rejects tampered %s bytes', async kind => {
    const state = await buildHarness();
    state.ports[kind] = async () => Buffer.from('tampered');
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow('digest mismatch');
  });

  test('rejects a different runtime hash', async () => {
    const state = await buildHarness();
    state.build.runtimeSha256 = '0'.repeat(64);
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow('runtime artifact mismatch');
  });

  test('rejects wrong CI commit before reading the registry', async () => {
    const state = await buildHarness();
    state.github.mockResolvedValueOnce({ head_sha: 'f'.repeat(40), status: 'completed', conclusion: 'success', path: '.github/workflows/genesis-block07-canonical-ci.yml' });
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow('CI commit mismatch');
    expect(state.ports.manifest).not.toHaveBeenCalled();
  });

  test('rejects truncated source trees', async () => {
    const state = await buildHarness();
    const original = state.github.getMockImplementation()!;
    state.github.mockImplementation(path => path.startsWith('git/trees/') ? Promise.resolve({ truncated: true, tree: [] }) : original(path));
    await expect(verifyGenesisBuildEvidence(state.build, state.ports)).rejects.toThrow();
    expect(state.ports.manifest).not.toHaveBeenCalled();
  });

  test.each(['app/dist/.wh.index.js', 'app/.wh..wh..opq'])('rejects a runtime-affecting whiteout: %s', async name => {
    const blob = await layer([{ name, value: '' }]);
    await expect(runtimeHashInLayer(blob, 'application/vnd.oci.image.layer.v1.tar+gzip')).rejects.toThrow('whiteouts');
  });

  test('rejects an ancestor symlink and an unsupported compression format', async () => {
    const blob = await layer([{ name: 'app/dist', type: 'symlink', value: '' }]);
    await expect(runtimeHashInLayer(blob, 'application/vnd.oci.image.layer.v1.tar+gzip')).rejects.toThrow('ambiguous links');
    await expect(runtimeHashInLayer(blob, 'application/vnd.oci.image.layer.v1.tar+zstd')).rejects.toThrow('Unsupported');
  });
});

describe('Genesis SDK protocol gate', () => {
  async function exercise(mode: 'valid' | 'session' | 'stream' | 'wrong-correlation' | 'partial' | 'tool-error') {
    const app = express();
    app.use(express.json());
    const calls: string[] = [];
    app.all('/mcp', async (req, res) => {
      expect(req.headers.cookie).toBeUndefined();
      expect(req.headers['mcp-session-id']).toBeUndefined();
      if (req.method !== 'POST') { res.setHeader('Allow', 'POST'); res.status(405).json({ error: 'Method not allowed' }); return; }
      calls.push(String(req.body.method));
      const server = new McpServer({ name: 'genesis-test', version: '1.0.0' });
      const tool = server.tool.bind(server) as unknown as (
        name: string, schema: Record<string, z.ZodTypeAny>, handler: (args: Record<string, unknown>) => Promise<CallToolResult>
      ) => void;
      tool('genesis_getRoot', { correlationId: z.string() }, async args => ({ content: [{ type: 'text', text: JSON.stringify({
        correlationId: mode === 'wrong-correlation' ? 'wrong' : args.correlationId,
        root: { block_height: '0', content_hash: 'a'.repeat(64) },
        head: { block_height: '1', content_hash: 'b'.repeat(64) }, totalAnchors: '2',
      }) }] }));
      tool('genesis_verifyChain', { correlationId: z.string(), fromHeight: z.number(), maxBlocks: z.number() }, async args => ({
        isError: mode === 'tool-error',
        content: [{ type: 'text', text: JSON.stringify({ correlationId: args.correlationId, valid: true, verifiedBlocks: mode === 'partial' ? 1 : 2 }) }],
      }));
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
      res.once('close', () => { void server.close(); });
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
    });
    const listener = createServer(app);
    listener.listen(0, '127.0.0.1');
    await once(listener, 'listening');
    const address = listener.address();
    if (!address || typeof address === 'string') throw new Error('No test listener');
    const origin = `http://127.0.0.1:${address.port}`;
    const http: typeof fetch = async (url, init) => {
      const response = await fetch(url, init);
      const headers = new Headers(response.headers);
      if (mode === 'session') headers.set('mcp-session-id', 'old-server-session');
      if (mode === 'stream') headers.set('content-type', 'text/event-stream');
      return new Response(response.body, { status: response.status, headers });
    };
    try { await verifyGenesisProtocol(http, correlationId, origin); }
    finally { listener.closeAllConnections(); await new Promise<void>((done, reject) => listener.close(error => error ? reject(error) : done())); }
    expect(calls).toEqual(expect.arrayContaining(['initialize', 'notifications/initialized', 'tools/list', 'tools/call']));
  }

  test('completes the real SDK handshake and read-only tool sequence', async () => {
    await expect(exercise('valid')).resolves.toBeUndefined();
  });
  test.each(['session', 'stream', 'wrong-correlation', 'partial', 'tool-error'] as const)('rejects %s responses', async mode => {
    await expect(exercise(mode)).rejects.toThrow();
  });
});

describe('Genesis executor registration', () => {
  const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const spec = parseYaml(readFileSync(resolve(__dirname, '../../../config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml'), 'utf8'));
  test('ships the registered specification with the executor runtime', () => {
    const dockerfile = readFileSync(resolve(__dirname, '../Dockerfile'), 'utf8');
    expect(dockerfile).toContain('COPY config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml');
    expect(spec.runbookId).toBe(MCP_GENESIS_ROLLOUT_RUNBOOK_ID);
    expect(dockerfile).toContain('COPY --from=runtime-payload');
  });
  test('registers only the fixed Genesis image rollout behind the shared gate', () => {
    const start = source.indexOf('runbookId: MCP_GENESIS_ROLLOUT_RUNBOOK_ID,');
    const end = source.indexOf('runbookId: SENTINEL_RECOVERY_RUNBOOK_ID,', start);
    const registration = source.slice(start, end);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain("parseBooleanEnv('RUNBOOK_DISABLE_MCP_GENESIS_ROLLOUT', false)");
    expect(source).toContain('await dispatchGenesisMcpRolloutRunbook(corrId, runbookId, parameters)');
    expect(source).toContain("dispatched.rollback === 'FAILED' ? 'CRITICAL' : 'HIGH'");
    expect(spec.gate).toMatchObject({ rs256ApprovalEnvelopeRequired: true, pnrPreflightRequired: true, killSwitchBlocks: true });
    expect(spec.effects).toMatchObject({ imageOnly: true, genesisActivation: false, registryMutation: false, databaseMutation: false });
    expect(spec.registration).toMatchObject({ registered: true, executable: true, executionApproved: false });
  });
  test('specification permits exactly both immutable repositories without changing the target', () => {
    expect(spec.target).toMatchObject({
      context: 'akskoreneet', namespace: 'korenet-copilot', deployment: 'mcp-genesis', container: 'mcp-genesis',
    });
    expect(spec.target.imageRepositories).toEqual([
      'korenetsacr.azurecr.io/mcp/genesis', 'korenetsacr.azurecr.io/genesis',
    ]);
    for (const key of ['image', 'rollbackImage'] as const) {
      const pattern = new RegExp(spec.parametersSchema.properties[key].pattern);
      for (const repository of ['genesis', 'mcp/genesis'] as const) {
        expect(pattern.test(parameters(repository)[key])).toBe(true);
      }
      expect(pattern.test(`korenetsacr.azurecr.io/other/genesis@sha256:${'a'.repeat(64)}`)).toBe(false);
      expect(pattern.test('korenetsacr.azurecr.io/genesis:latest')).toBe(false);
    }
    expect(spec.gate).toMatchObject({
      rs256ApprovalEnvelopeRequired: true, nonceAntiReplayRequired: true,
      authorizedReviewedSourceRequired: true, immutableCandidateAndRollbackImagesRequired: true,
    });
  });
  test('declares least-privilege prerequisites that match the adapter, without port-forward or client mTLS', () => {
    const manifests = resolve(__dirname, '../../../deploy/k8s/mcp-runbook-executor');
    const rbac = parseYaml(readFileSync(resolve(manifests, 'rbac-mcp-genesis-rollout.yaml'), 'utf8').split(/^---$/m)[0]!);
    expect(rbac.rules).toEqual([
      { apiGroups: ['apps'], resources: ['deployments'], resourceNames: ['mcp-genesis'], verbs: ['get', 'patch'] },
      { apiGroups: ['apps'], resources: ['replicasets'], verbs: ['get', 'list'] },
      { apiGroups: [''], resources: ['pods'], verbs: ['get', 'list'] },
    ]);
    const patch = parseYaml(readFileSync(resolve(manifests, 'genesis-rollout-prerequisites.patch.yaml'), 'utf8'));
    const env = patch.spec.template.spec.containers[0].env as Array<{ name: string; value?: string }>;
    expect(env.map(entry => entry.name).sort()).toEqual(['GENESIS_ROLLOUT_EVIDENCE_DIR', 'GENESIS_ROLLOUT_GITHUB_TOKEN_FILE']);
    expect(env.every(entry => typeof entry.value === 'string' && !/token|secret|ghp_|github_pat_/i.test(entry.value.replace('github-token', '')))).toBe(true);
    expect(patch.spec.template.spec.volumes[0].csi.volumeAttributes.secretProviderClass).toBe('runbook-executor-genesis-rollout');
    const provider = parseYaml(readFileSync(resolve(manifests, 'genesis-rollout-secretproviderclass.yaml'), 'utf8'));
    expect(provider.metadata.name).toBe('runbook-executor-genesis-rollout');
    expect(provider.spec.parameters.objects).toContain('objectName: GENESIS-ROLLOUT-GITHUB-READ-TOKEN');
    expect(provider.spec.secretObjects).toBeUndefined();
    const prerequisites = (spec.implementation.runtimePrerequisites as string[]).join('\n');
    expect(prerequisites).toContain('no pods/portforward grant is used');
    expect(prerequisites).toContain('registries/pull/read');
    expect(prerequisites).not.toMatch(/GENESIS_ROLLOUT_CLIENT_CERT_FILE.*required/);
  });
});
