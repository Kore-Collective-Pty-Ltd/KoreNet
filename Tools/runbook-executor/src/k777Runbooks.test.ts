import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

import { type AsyncProcessResult } from './asyncProcess';
import {
  ALL_K777_RUNBOOK_IDS,
  executeK777Runbook,
  type HttpClient,
  type K777Deps,
  k777RunbookRegistrations,
  PREVIOUS_SELECTOR_ANNOTATION,
} from './k777Runbooks';

const REPO_ROOT = path.resolve(__dirname, '../../..');
const CORRELATION_ID = '3a1d2c4e-5f60-4718-8a9b-0c1d2e3f4a5b';
const TENANT_ID = '9b8a7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d';
const DIGEST = `sha256:${'a'.repeat(64)}`;
const CRM_IMAGE = `korenetsacr.azurecr.io/crm-portal@${DIGEST}`;

type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

function done(stdout = '', status: AsyncProcessResult['status'] = 'COMPLETED', stderr = ''): AsyncProcessResult {
  return { status, exitCode: status === 'COMPLETED' ? 0 : 1, stdoutTail: stdout, stderrTail: stderr } as AsyncProcessResult;
}

function liveDeployment(name: string, container: string, image: string): Json {
  return {
    apiVersion: 'apps/v1', kind: 'Deployment',
    metadata: { name, namespace: 'default', labels: { app: name } },
    spec: {
      replicas: 2,
      selector: { matchLabels: { app: name } },
      template: { metadata: { labels: { app: name } }, spec: { containers: [{ name: container, image }] } },
    },
    status: { readyReplicas: 2 },
  };
}

/** Stateful stand-in for kubectl over services, deployments, statefulsets and pods. */
class FakeCluster {
  services = new Map<string, Json>();
  deployments = new Map<string, Json>();
  statefulsets = new Map<string, Json>();
  statefulPods: Json[] = [];
  calls: string[][] = [];
  rolloutStatus: AsyncProcessResult['status'] = 'COMPLETED';
  podsReady = true;

  addSite(name: string, port: number, image = 'korenetsacr.azurecr.io/crm-portal:old'): void {
    this.deployments.set(name, liveDeployment(name, name, image));
    this.services.set(name, { metadata: { name, annotations: {} }, spec: { selector: { app: name }, ports: [{ port }] } });
  }

  /** ncd-portal as observed live: 2 replicas, one settled revision. */
  addNcd(image: string): void {
    const revision = 'ncd-portal-7cb64b9449';
    this.statefulsets.set('ncd-portal', {
      metadata: { name: 'ncd-portal', generation: 4 },
      spec: {
        replicas: 2, selector: { matchLabels: { app: 'ncd-portal' } },
        template: { spec: { containers: [{ name: 'african-ai-sidecar', image: 'sidecar' }, { name: 'ncd-portal', image }] } },
      },
      status: { observedGeneration: 4, readyReplicas: 2, currentRevision: revision, updateRevision: revision },
    });
    this.statefulPods = [0, 1].map((i) => ({
      metadata: { name: `ncd-portal-${i}`, labels: { app: 'ncd-portal', 'controller-revision-hash': revision } },
      spec: { containers: [{ name: 'ncd-portal', image }] },
      status: { containerStatuses: [{ name: 'ncd-portal', ready: true, imageID: `korenetsacr.azurecr.io/korenet/ncd-portal@sha256:${'c'.repeat(64)}` }] },
    }));
  }

  kube = async (args: string[]): Promise<AsyncProcessResult> => {
    this.calls.push(args);
    const [verb, kind, name] = args;
    if (verb === 'get' && kind === 'pods') return done(JSON.stringify({ items: this.pods(args[args.indexOf('-l') + 1]) }));
    if (verb === 'get') {
      const store = kind === 'service' ? this.services : kind === 'deployment' ? this.deployments
        : kind === 'statefulset' ? this.statefulsets : null;
      const found = store?.get(name);
      return found ? done(JSON.stringify(found)) : done('', 'FAILED', `Error from server (NotFound): ${kind} "${name}" not found`);
    }
    if (verb === 'apply') {
      const manifest = JSON.parse(fs.readFileSync(args[2], 'utf8')) as Json;
      if (manifest.kind === 'Deployment') {
        manifest.status = { readyReplicas: manifest.spec.replicas };
        this.deployments.set(manifest.metadata.name, manifest);
      } else {
        this.services.set(manifest.metadata.name, { ...manifest, metadata: { ...manifest.metadata, annotations: {} } });
      }
      return done('configured');
    }
    if (verb === 'rollout' && kind === 'status') return done('', this.rolloutStatus, 'progress deadline exceeded');
    if (verb === 'delete') {
      (kind === 'service' ? this.services : this.deployments).delete(name);
      return done('deleted');
    }
    if (verb === 'patch') {
      const service = this.services.get(name)!;
      const patch = JSON.parse(args[args.indexOf('-p') + 1]) as Json;
      if (patch.spec?.selector) service.spec.selector = patch.spec.selector;
      for (const [k, v] of Object.entries((patch.metadata?.annotations ?? {}) as Json)) {
        if (v === null) delete service.metadata.annotations[k];
        else service.metadata.annotations[k] = v;
      }
      return done('patched');
    }
    if (verb === 'auth') return done('yes\n');
    return done();
  };

  private pods(selector: string): Json[] {
    const wanted = Object.fromEntries(selector.split(',').map((pair) => pair.split('=')));
    const stateful = this.statefulPods.filter((p) => Object.entries(wanted).every(([k, v]) => p.metadata.labels[k] === v));
    return [...stateful, ...[...this.deployments.values()]
      .filter((d) => Object.entries(wanted).every(([k, v]) => d.spec.template.metadata.labels[k] === v))
      .map((d) => {
        const container = d.spec.template.spec.containers[0];
        return {
          status: {
            containerStatuses: [{
              name: container.name, ready: this.podsReady,
              imageID: `korenetsacr.azurecr.io/x@${String(container.image).split('@')[1] ?? 'none'}`,
            }],
          },
        };
      })];
  }
}

type Route = (method: string, url: string, body?: string) => { status: number; body: string } | undefined;

function fakeHttp(routes: Route, healthy: (url: string) => boolean = () => true) {
  const calls: { method: string; url: string; body?: string }[] = [];
  const http: HttpClient = async (url, init) => {
    calls.push({ method: init.method, url, body: init.body });
    if (url.includes('.svc.cluster.local:') && !url.includes('korenet-korenet-api')) {
      return { status: healthy(url) ? 200 : 503, body: '' };
    }
    const routed = routes(init.method, url, init.body);
    if (!routed) throw new Error('connection reset');
    return routed;
  };
  return { http, calls };
}

function deps(overrides: Partial<K777Deps> & Pick<K777Deps, 'kube' | 'http'>): K777Deps {
  return {
    repoRoot: REPO_ROOT,
    apiBaseUrl: 'http://korenet-korenet-api.default.svc.cluster.local:8080',
    apiAllowedHosts: ['korenet-korenet-api.default.svc.cluster.local'],
    apiToken: () => 'test-token',
    sleep: async () => undefined,
    now: () => new Date('2026-11-30T12:00:00Z'),
    ...overrides,
  };
}

function run(runbookId: string, parameters: Json, d: K777Deps, isRegisteredRail = (id: string) => id === 'RB-RAIL-USD-001') {
  return executeK777Runbook({ runbookId, parameters, correlationId: CORRELATION_ID, deps: d, isRegisteredRail });
}

/** A copy of the release folder with targets edited, for topology-dependent cases. */
function repoWithTargets(edit: (targets: Json) => void): string {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'k777-repo-'));
  const release = path.join(root, 'release', 'korenet-777');
  fs.mkdirSync(release, { recursive: true });
  for (const file of ['manifest.json', 'approval-policy.json']) {
    fs.copyFileSync(path.join(REPO_ROOT, 'release', 'korenet-777', file), path.join(release, file));
  }
  const document = JSON.parse(fs.readFileSync(path.join(REPO_ROOT, 'release', 'korenet-777', 'deploy-targets.json'), 'utf8')) as Json;
  edit(document.targets);
  fs.writeFileSync(path.join(release, 'deploy-targets.json'), JSON.stringify(document));
  return root;
}

describe('K777 executor wiring', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

  it('packages every release file the handlers read at runtime', () => {
    const payload = fs.readFileSync(path.join(__dirname, '..', 'runtime-payload-manifest.txt'), 'utf8');
    const files = ['manifest.json', 'approval-policy.json', 'deploy-targets.json',
      'artifacts/treasury-777-workflow.json', 'artifacts/payroll-777-workflow.json'];
    for (const file of files) expect(payload).toContain(`release/korenet-777/${file}|release/korenet-777/${file}`);
  });

  it('registers the runbooks and gates them before dispatch', () => {
    expect(source).toContain('...k777RunbookRegistrations((name) => parseBooleanEnv(name, false))');
    const band = source.indexOf('approvalDecision = await verifyK777Approval({');
    const pnr = source.indexOf('checkPnrPreflight(', band);
    const dispatch = source.indexOf('} else if (isK777RunbookId(runbookId)) {');
    expect(band).toBeGreaterThan(0);
    expect(pnr).toBeGreaterThan(band);
    expect(dispatch).toBeGreaterThan(pnr);
    const branch = source.slice(dispatch, dispatch + 1600);
    expect(branch).toContain("event: 'K777_RUNBOOK_NOT_COMPLETED'");
    expect(branch).toContain('k777Result.errorTopic');
    expect(branch).toContain("k777Result.status !== 'COMPLETED'");
  });
});

describe('K777 registrations', () => {
  it('registers all 16 runbooks as ACTIVE, READY and gated', () => {
    const registrations = k777RunbookRegistrations(() => false);
    expect(registrations).toHaveLength(16);
    expect(new Set(registrations.map((r) => r.runbookId))).toEqual(ALL_K777_RUNBOOK_IDS);
    for (const r of registrations) {
      expect(r).toMatchObject({
        registered: true, executable: true, disabledForExecution: false, registrationStatus: 'ACTIVE',
        implementationStatus: 'READY', pnrPreflightRequired: true, approvalEnvelopeRequired: true,
        executionIntentRequired: true, confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${r.runbookId}`,
      });
      expect(fs.existsSync(path.join(REPO_ROOT, r.specPath))).toBe(true);
    }
    expect(registrations.filter((r) => r.movesMoney).map((r) => r.runbookId).sort()).toEqual([
      'RB-K777-PAYROLL-RELEASE', 'RB-K777-PAYROLL-RESERVE', 'RB-K777-TREASURY-INSTRUCT', 'RB-K777-TREASURY-RESERVE',
    ]);
  });

  it('disables every runbook with the global kill flag and one with its own flag', () => {
    expect(k777RunbookRegistrations((n) => n === 'RUNBOOK_DISABLE_K777').every((r) => r.disabledForExecution)).toBe(true);
    const one = k777RunbookRegistrations((n) => n === 'RUNBOOK_DISABLE_K777_ROLLBACK');
    expect(one.filter((r) => r.disabledForExecution).map((r) => r.runbookId)).toEqual(['RB-K777-ROLLBACK']);
  });
});

describe('K777 mapping validation', () => {
  it('reads the cluster and reports RBAC without mutating anything', async () => {
    const cluster = new FakeCluster();
    cluster.addSite('crm-portal', 8080);
    cluster.addSite('kcm1-frontend', 80);
    cluster.addSite('cardportal', 8080);
    const result = await run('RB-K777-LIVE-AZURE-MAPPING-VALIDATION-AFTER-APPROVAL', {}, deps({ kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    expect(cluster.calls.every(([verb]) => verb === 'get' || verb === 'auth')).toBe(true);
    expect(result.status).toBe('FAILED');
    expect(result.message).toContain('NCD: mapping does not match the cluster');
    expect(result.receipts.map((r) => [r.kind, r.status])).toEqual([
      ['live-azure-mappings', 'FAIL'], ['identity-authorization', 'PASS'],
    ]);
  });
});

describe('K777 blue/green deploy', () => {
  it('deploys a digest-pinned candidate that receives no traffic', async () => {
    const cluster = new FakeCluster();
    cluster.addSite('crm-portal', 8080);
    const { http } = fakeHttp(() => undefined);
    const result = await run('RB-K777-DEPLOY-CRM-CONTROL-CENTRE', { image: CRM_IMAGE }, deps({ kube: cluster.kube, http }));
    expect(result.status).toBe('COMPLETED');
    const candidate = cluster.deployments.get('crm-portal-k777')!;
    expect(candidate.spec.template.spec.containers[0].image).toBe(CRM_IMAGE);
    expect(candidate.spec.selector.matchLabels).toEqual({ app: 'crm-portal-k777' });
    expect(cluster.services.get('crm-portal')!.spec.selector).toEqual({ app: 'crm-portal' });
    expect(cluster.services.get('crm-portal-k777-candidate')!.spec.selector).toEqual({ app: 'crm-portal-k777' });
    expect(result.receipts.map((r) => r.kind)).toEqual(['deployment-receipts', 'rollout-receipts']);
  });

  it.each([
    ['rollout', (c: FakeCluster) => { c.rolloutStatus = 'FAILED'; }, () => true],
    ['digest', (c: FakeCluster) => { c.podsReady = false; }, () => true],
    ['probe', () => undefined, (url: string) => !url.includes('-k777-candidate')],
  ])('rolls the candidate back when the %s gate fails', async (_gate, arrange, healthy) => {
    const cluster = new FakeCluster();
    cluster.addSite('crm-portal', 8080);
    arrange(cluster);
    const { http } = fakeHttp(() => undefined, healthy);
    const result = await run('RB-K777-DEPLOY-CRM-CONTROL-CENTRE', { image: CRM_IMAGE }, deps({ kube: cluster.kube, http }));
    expect(result).toMatchObject({ status: 'FAILED', outputs: { errorCode: 'DEPLOY_HEALTH_GATE_FAILED' } });
    expect(cluster.deployments.has('crm-portal-k777')).toBe(false);
    expect(result.steps.some((s) => s.name === 'auto_rollback')).toBe(true);
    expect(cluster.services.get('crm-portal')!.spec.selector).toEqual({ app: 'crm-portal' });
  });

  it('fails closed when a target has no confirmed readiness path', async () => {
    const root = repoWithTargets((t) => { t.CRM.readinessPath = null; });
    const cluster = new FakeCluster();
    cluster.addSite('crm-portal', 8080);
    const result = await run('RB-K777-DEPLOY-CRM-CONTROL-CENTRE', { image: CRM_IMAGE },
      deps({ repoRoot: root, kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    expect(result.outputs).toEqual({ errorCode: 'READINESS_PATH_NOT_MAPPED' });
    expect(cluster.calls).toHaveLength(0);
    fs.rmSync(root, { recursive: true, force: true });
  });

  it.each([
    ['RB-K777-DEPLOY-CRM-CONTROL-CENTRE', { image: 'korenetsacr.azurecr.io/crm-portal:latest' }, 'INVALID_PARAMETER'],
    ['RB-K777-DEPLOY-CRM-CONTROL-CENTRE', { image: `evil.io/crm-portal@${DIGEST}` }, 'INVALID_PARAMETER'],
  ])('fails closed for %s with %p', async (runbookId, parameters, code) => {
    const cluster = new FakeCluster();
    cluster.addSite('crm-portal', 8080);
    const result = await run(runbookId, parameters, deps({ kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    expect(result).toMatchObject({ status: 'FAILED', outputs: { errorCode: code } });
    expect(cluster.calls.some(([verb]) => verb === 'apply')).toBe(false);
  });

  it('refuses to overwrite a shared candidate staged for the peer site', async () => {
    const root = repoWithTargets((t) => { t.CARD.readinessPath = '/health'; t.KCM2.readinessPath = '/health'; });
    const cluster = new FakeCluster();
    cluster.addSite('cardportal', 8080);
    const staged = liveDeployment('cardportal-k777', 'cardportal', `korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:${'b'.repeat(64)}`);
    staged.metadata.annotations = { 'korenet.cloud/k777-image': staged.spec.template.spec.containers[0].image };
    cluster.deployments.set('cardportal-k777', staged);
    const result = await run('RB-K777-DEPLOY-KCM2', { image: `korenetsacr.azurecr.io/korenet/kcm2-portal@${DIGEST}` },
      deps({ repoRoot: root, kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    expect(result.outputs).toEqual({ errorCode: 'SHARED_TARGET_CONFLICT' });
    fs.rmSync(root, { recursive: true, force: true });
  });
});

describe('K777 workflow bindings', () => {
  const NOT_FOUND = '{"reasonCode":"RESERVATION_NOT_FOUND","message":"not found"}';
  const api = (status = 404, body = NOT_FOUND) => (method: string, url: string) =>
    (method === 'GET' && url.includes('/api/v1/treasury/reservations/k777-binding-probe-') ? { status, body } : undefined);

  it('registers SHARED, TREASURY and PAYROLL as bindings, not blue/green deploys', () => {
    const byId = new Map(k777RunbookRegistrations(() => false).map((r) => [r.runbookId, r]));
    for (const id of ['RB-K777-DEPLOY-FOUNDATION-SHARED-CONTRACTS', 'RB-K777-DEPLOY-TREASURY-WORKFLOW', 'RB-K777-DEPLOY-PAYROLL-WORKFLOW']) {
      expect(byId.get(id)).toMatchObject({ executionPath: 'k777-workflow-binding', requiredParams: ['tenantId', 'executionIntentObject'] });
    }
  });

  it.each([
    ['RB-K777-DEPLOY-TREASURY-WORKFLOW', 'TREASURY', ['crm-portal', 'cardportal']],
    ['RB-K777-DEPLOY-PAYROLL-WORKFLOW', 'PAYROLL', ['kcm1-frontend', 'cardportal', 'ncd-portal']],
    ['RB-K777-DEPLOY-FOUNDATION-SHARED-CONTRACTS', 'SHARED', ['crm-portal', 'kcm1-frontend', 'cardportal', 'ncd-portal']],
  ])('binds %s to its owner sites without touching the cluster', async (runbookId, unit, services) => {
    const cluster = new FakeCluster();
    const { http, calls } = fakeHttp(api());
    const putArtifact = jest.fn(async () => `artifact://k777-binding-${unit.toLowerCase()}.json`);
    const result = await run(runbookId, { tenantId: TENANT_ID }, deps({ kube: cluster.kube, http, putArtifact }));
    expect(result).toMatchObject({ status: 'COMPLETED', movesMoney: false });
    expect(cluster.calls).toHaveLength(0);
    expect(calls.filter((c) => !c.url.includes('korenet-korenet-api')).map((c) => c.url.split('//')[1].split('.')[0]).sort())
      .toEqual([...new Set(services)].sort());
    expect(calls.filter((c) => c.url.includes('korenet-korenet-api')).every((c) => c.method === 'GET')).toBe(true);
    expect(putArtifact).toHaveBeenCalledWith(TENANT_ID, CORRELATION_ID, `k777-binding-${unit.toLowerCase()}.json`, expect.any(Buffer));
    expect(result.receipts.map((r) => [r.kind, r.scope, r.status])).toEqual([
      ['deployment-receipts', unit, 'PASS'], ['rollout-receipts', unit, 'PASS'],
    ]);
    if (unit !== 'SHARED') expect(result.outputs['activation']).toMatchObject({ artifact: { artifactSha256: expect.stringMatching(/^sha256:[a-f0-9]{64}$/) } });
  });

  it.each([
    [api(401, '{}'), () => true, 'DATA_PATH_UNAUTHORIZED'],
    [api(404, '<html>no route</html>'), () => true, 'DATA_PATH_UNAVAILABLE'],
    [() => undefined, () => true, 'DATA_PATH_UNAVAILABLE'],
    [api(), (url: string) => !url.includes('ncd-portal'), 'OWNER_UNHEALTHY'],
  ])('fails closed and records nothing (%#)', async (routes, healthy, code) => {
    const { http } = fakeHttp(routes, healthy);
    const putArtifact = jest.fn();
    const result = await run('RB-K777-DEPLOY-PAYROLL-WORKFLOW', { tenantId: TENANT_ID },
      deps({ kube: new FakeCluster().kube, http, putArtifact }));
    expect(result).toMatchObject({ status: 'FAILED', outputs: { errorCode: code } });
    expect(putArtifact).not.toHaveBeenCalled();
  });

  it.each([
    [(t: Json) => { t.TREASURY = null; }, 'TARGET_NOT_MAPPED'],
    [(t: Json) => { t.TREASURY.owners = ['CRM']; }, 'ARTIFACT_MISMATCH'],
    [(t: Json) => { t.TREASURY.artifact.file = '../../manifest.json'; }, 'ARTIFACT_NOT_IN_MANIFEST'],
    [(t: Json) => { t.KCM2 = null; }, 'OWNER_NOT_MAPPED'],
  ])('rejects an invalid binding (%#)', async (edit, code) => {
    const root = repoWithTargets(edit);
    fs.mkdirSync(path.join(root, 'release', 'korenet-777', 'artifacts'), { recursive: true });
    fs.copyFileSync(path.join(REPO_ROOT, 'release', 'korenet-777', 'artifacts', 'treasury-777-workflow.json'),
      path.join(root, 'release', 'korenet-777', 'artifacts', 'treasury-777-workflow.json'));
    const result = await run('RB-K777-DEPLOY-TREASURY-WORKFLOW', { tenantId: TENANT_ID },
      deps({ repoRoot: root, kube: new FakeCluster().kube, http: fakeHttp(api()).http, putArtifact: jest.fn() }));
    expect(result.outputs).toEqual({ errorCode: code });
    fs.rmSync(root, { recursive: true, force: true });
  });

  it('refuses a binding unit in the traffic switch', async () => {
    const result = await run('RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC', { sites: ['TREASURY'], siteDecisions: { TREASURY: 'CONDITIONAL_GO' } },
      deps({ kube: new FakeCluster().kube, http: fakeHttp(api()).http }));
    expect(result.outputs).toEqual({ errorCode: 'NOT_A_SITE' });
  });
});

describe('K777 traffic and rollback', () => {
  async function deployedCluster(): Promise<FakeCluster> {
    const cluster = new FakeCluster();
    cluster.addSite('crm-portal', 8080);
    await run('RB-K777-DEPLOY-CRM-CONTROL-CENTRE', { image: CRM_IMAGE }, deps({ kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    return cluster;
  }

  it('switches only CONDITIONAL_GO sites and rolls back to the recorded selector', async () => {
    const cluster = await deployedCluster();
    const { http } = fakeHttp(() => undefined);
    const enabled = await run('RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC',
      { sites: ['CRM'], siteDecisions: { CRM: 'CONDITIONAL_GO' } }, deps({ kube: cluster.kube, http }));
    expect(enabled.status).toBe('COMPLETED');
    const service = cluster.services.get('crm-portal')!;
    expect(service.spec.selector).toEqual({ app: 'crm-portal-k777' });
    expect(JSON.parse(service.metadata.annotations[PREVIOUS_SELECTOR_ANNOTATION])).toEqual({ app: 'crm-portal' });

    const rolledBack = await run('RB-K777-ROLLBACK', { units: ['CRM'] }, deps({ kube: cluster.kube, http }));
    expect(rolledBack.status).toBe('COMPLETED');
    expect(service.spec.selector).toEqual({ app: 'crm-portal' });
    expect(service.metadata.annotations[PREVIOUS_SELECTOR_ANNOTATION]).toBeUndefined();
    expect(cluster.services.has('crm-portal-k777-candidate')).toBe(false);
  });

  it('restores the selector when the live probe fails after switching', async () => {
    const cluster = await deployedCluster();
    const { http } = fakeHttp(() => undefined, (url) => url.includes('-k777-candidate'));
    const result = await run('RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC',
      { sites: ['CRM'], siteDecisions: { CRM: 'CONDITIONAL_GO' } }, deps({ kube: cluster.kube, http }));
    expect(result.outputs).toEqual({ errorCode: 'TRAFFIC_HEALTH_GATE_FAILED' });
    expect(cluster.services.get('crm-portal')!.spec.selector).toEqual({ app: 'crm-portal' });
  });

  it('refuses a site that is not CONDITIONAL_GO', async () => {
    const cluster = await deployedCluster();
    const result = await run('RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC',
      { sites: ['CRM'], siteDecisions: { CRM: 'NO_GO' } }, deps({ kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    expect(result.outputs).toEqual({ errorCode: 'SITE_NOT_VERIFIED' });
    expect(cluster.calls.some(([verb]) => verb === 'patch')).toBe(false);
  });

  it('requires shared-service sites to switch together', async () => {
    const root = repoWithTargets((t) => { t.CARD.readinessPath = '/health'; t.KCM2.readinessPath = '/health'; });
    const cluster = new FakeCluster();
    const result = await run('RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC',
      { sites: ['CARD'], siteDecisions: { CARD: 'CONDITIONAL_GO' } },
      deps({ repoRoot: root, kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    expect(result.outputs).toEqual({ errorCode: 'SHARED_TARGET_INCOMPLETE' });
    fs.rmSync(root, { recursive: true, force: true });
  });
});

describe('K777 NCD stateful release adoption', () => {
  const NCD_IMAGE = `korenetsacr.azurecr.io/korenet/ncd-portal:${'d'.repeat(40)}`;
  const ROLLOUT_ID = '7d6c5b4a-3928-4f17-8e6d-5c4b3a291807';
  const report = (overrides: Json = {}) => JSON.stringify({ correlationId: ROLLOUT_ID, mode: 'APPLIED', image: NCD_IMAGE, detail: 'ok', ...overrides });
  const rolloutRun = (overrides: Json = {}, phase = 'COMPLETED', runbookId = 'RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001') =>
    jest.fn(async () => ({
      runbook_id: runbookId, phase,
      result: { result: { status: 'COMPLETED', runbookId, script: { status: 'COMPLETED', exitCode: 0, stdoutTail: report(overrides) } } },
    }));
  const params = { tenantId: TENANT_ID, image: NCD_IMAGE, rolloutCorrelationId: ROLLOUT_ID };

  function ncdCluster(image = NCD_IMAGE): FakeCluster {
    const cluster = new FakeCluster();
    cluster.addNcd(image);
    return cluster;
  }

  it('registers DEPLOY-NCD as a read-only adoption of the governed rollout', () => {
    const ncd = k777RunbookRegistrations(() => false).find((r) => r.runbookId === 'RB-K777-DEPLOY-NCD');
    expect(ncd).toMatchObject({
      executionPath: 'k777-stateful-rollout-adoption',
      requiredParams: ['tenantId', 'image', 'rolloutCorrelationId', 'executionIntentObject'],
    });
  });

  it('adopts a completed governed rollout after re-verifying the live StatefulSet', async () => {
    const cluster = ncdCluster();
    const { http, calls } = fakeHttp(() => undefined);
    const getRun = rolloutRun();
    const result = await run('RB-K777-DEPLOY-NCD', params, deps({ kube: cluster.kube, http, getRun }));
    expect(result).toMatchObject({ status: 'COMPLETED', outputs: { rolloutCorrelationId: ROLLOUT_ID, revision: 'ncd-portal-7cb64b9449' } });
    expect(getRun).toHaveBeenCalledWith(TENANT_ID, ROLLOUT_ID);
    expect(cluster.calls.every(([verb]) => verb === 'get')).toBe(true);
    expect(calls.map((c) => c.url)).toEqual(['http://ncd-portal.default.svc.cluster.local:8080/ready']);
    expect(result.receipts.map((r) => [r.kind, r.scope, r.stage])).toEqual([
      ['deployment-receipts', 'NCD', 'DEPLOY_NCD'], ['rollout-receipts', 'NCD', 'DEPLOY_NCD'],
    ]);
  });

  it.each([
    ['dry run', rolloutRun({ mode: 'DRY_RUN' }), () => ncdCluster(), 'ROLLOUT_WAS_DRY_RUN'],
    ['other image', rolloutRun({ image: `korenetsacr.azurecr.io/korenet/ncd-portal:${'e'.repeat(40)}` }), () => ncdCluster(), 'ROLLOUT_RUN_MISMATCH'],
    ['failed run', rolloutRun({}, 'FAILED'), () => ncdCluster(), 'ROLLOUT_NOT_COMPLETED'],
    ['other runbook', rolloutRun({}, 'COMPLETED', 'RB-OTHER-001'), () => ncdCluster(), 'ROLLOUT_RUN_MISMATCH'],
    ['live drift', rolloutRun(), () => ncdCluster(`korenetsacr.azurecr.io/korenet/ncd-portal:${'f'.repeat(40)}`), 'LIVE_IMAGE_MISMATCH'],
    ['unready pod', rolloutRun(), () => { const c = ncdCluster(); c.statefulPods[1].status.containerStatuses[0].ready = false; return c; }, 'ROLLOUT_NOT_SETTLED'],
    ['revision split', rolloutRun(), () => { const c = ncdCluster(); c.statefulsets.get('ncd-portal')!.status.currentRevision = 'old'; return c; }, 'ROLLOUT_NOT_SETTLED'],
  ])('fails closed on %s', async (_name, getRun, cluster, code) => {
    const result = await run('RB-K777-DEPLOY-NCD', params, deps({ kube: cluster().kube, http: fakeHttp(() => undefined).http, getRun }));
    expect(result).toMatchObject({ status: 'FAILED', outputs: { errorCode: code } });
  });

  it('fails the health gate when readiness is down', async () => {
    const { http } = fakeHttp(() => undefined, () => false);
    const result = await run('RB-K777-DEPLOY-NCD', params, deps({ kube: ncdCluster().kube, http, getRun: rolloutRun() }));
    expect(result.outputs).toEqual({ errorCode: 'DEPLOY_HEALTH_GATE_FAILED' });
  });

  it('accepts only a commit-addressed image', async () => {
    const result = await run('RB-K777-DEPLOY-NCD', { ...params, image: `korenetsacr.azurecr.io/korenet/ncd-portal@${DIGEST}` },
      deps({ kube: ncdCluster().kube, http: fakeHttp(() => undefined).http, getRun: rolloutRun() }));
    expect(result.outputs).toEqual({ errorCode: 'INVALID_PARAMETER' });
  });

  it('records in-place traffic for NCD without switching any selector', async () => {
    const cluster = ncdCluster();
    const result = await run('RB-K777-ENABLE-ONLY-VERIFIED-TRAFFIC', { sites: ['NCD'], siteDecisions: { NCD: 'CONDITIONAL_GO' } },
      deps({ kube: cluster.kube, http: fakeHttp(() => undefined).http }));
    expect(result.status).toBe('COMPLETED');
    expect(cluster.calls.some(([verb]) => verb === 'patch')).toBe(false);
    expect(result.receipts[0]).toMatchObject({ kind: 'traffic-enable-receipts', scope: 'NCD', evidence: { mode: 'IN_PLACE_STATEFUL' } });
  });

  it('sends NCD rollback to its governed rollout runbook', async () => {
    const result = await run('RB-K777-ROLLBACK', { units: ['NCD'] }, deps({ kube: ncdCluster().kube, http: fakeHttp(() => undefined).http }));
    expect(result.outputs).toEqual({ errorCode: 'USE_GOVERNED_STATEFUL_ROLLBACK' });
    expect(result.message).toContain('RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001');
  });
});

describe('K777 go-live receipt publication', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(REPO_ROOT, 'release', 'korenet-777', 'manifest.json'), 'utf8')) as Json;
  const allGo = { CRM: 'GO', KCM1: 'GO', CARD: 'GO', KCM2: 'GO', NCD: 'GO' };

  it('persists a canonical receipt bound to the shipped manifest digest', async () => {
    const putArtifact = jest.fn(async () => 'artifact://k777-go-live-receipt.json');
    const result = await run('RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT', {
      tenantId: TENANT_ID, manifestDigest: manifest.manifestDigest, bundleDecision: 'GO', siteDecisions: allGo,
      receiptHeads: { CRM: 'sha256:1' },
    }, deps({ kube: new FakeCluster().kube, http: fakeHttp(() => undefined).http, putArtifact }));
    expect(result.status).toBe('COMPLETED');
    expect(putArtifact).toHaveBeenCalledWith(TENANT_ID, CORRELATION_ID, 'k777-go-live-receipt.json', expect.any(Buffer));
    expect(result.outputs['receipt']).toMatchObject({ manifestDigest: manifest.manifestDigest, bundleDecision: 'GO' });
  });

  it.each([
    [{ manifestDigest: `sha256:${'0'.repeat(64)}` }, 'MANIFEST_DIGEST_MISMATCH'],
    [{ bundleDecision: 'CONDITIONAL_GO' }, 'BUNDLE_NOT_GO'],
    [{ siteDecisions: { ...allGo, NCD: 'NO_GO' } }, 'SITE_NOT_GO'],
  ])('refuses %p', async (override, code) => {
    const putArtifact = jest.fn();
    const result = await run('RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT', {
      tenantId: TENANT_ID, manifestDigest: manifest.manifestDigest, bundleDecision: 'GO', siteDecisions: allGo,
      receiptHeads: { CRM: 'sha256:1' }, ...override,
    }, deps({ kube: new FakeCluster().kube, http: fakeHttp(() => undefined).http, putArtifact }));
    expect(result.outputs).toEqual({ errorCode: code });
    expect(putArtifact).not.toHaveBeenCalled();
  });
});

describe('K777 treasury reservation', () => {
  const reserve = {
    sourceVaultId: 'VAULT-USD-01', amount: '5000000.01', currency: 'USD', idempotencyKey: 'k777-res-1',
    reservationAmountApproved: true, mirrorZeroDoubleCount: true,
  };
  const booked = (amount = '5000000.01') =>
    `{"reservationId":"res-1","vaultId":"VAULT-USD-01","currency":"USD","amount":${amount},"status":"RESERVED","expiresAt":"2026-11-30T13:00:00Z","idempotent":false}`;

  it('prepares the reservation with the exact decimal amount', async () => {
    const { http, calls } = fakeHttp(() => ({ status: 200, body: booked() }));
    const result = await run('RB-K777-TREASURY-RESERVE', reserve, deps({ kube: new FakeCluster().kube, http }));
    expect(result).toMatchObject({ status: 'COMPLETED', movesMoney: true, outputs: { reservationId: 'res-1' } });
    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe('http://korenet-korenet-api.default.svc.cluster.local:8080/api/v1/treasury/reservations/prepare');
    expect(calls[0].body).toContain('"amount":5000000.01,');
    expect(JSON.parse(calls[0].body!)).toMatchObject({ vaultId: 'VAULT-USD-01', currency: 'USD', idempotencyKey: 'k777-res-1', ttlSeconds: 3600 });
  });

  it.each([
    [{ status: 422, body: '{"reasonCode":"INSUFFICIENT_FUNDS"}' }, 'FAILED', 'INSUFFICIENT_FUNDS'],
    [{ status: 409, body: '{}' }, 'FAILED', 'IDEMPOTENCY_CONFLICT'],
    [{ status: 502, body: '' }, 'UNKNOWN', 'RESERVATION_OUTCOME_UNKNOWN'],
    [{ status: 200, body: booked('5000000.00') }, 'RECONCILING', 'RESERVATION_MISMATCH'],
    [undefined, 'UNKNOWN', 'API_UNREACHABLE'],
  ])('maps %p to %s', async (response, status, code) => {
    const { http } = fakeHttp(() => response);
    const result = await run('RB-K777-TREASURY-RESERVE', reserve, deps({ kube: new FakeCluster().kube, http }));
    expect(result).toMatchObject({ status, outputs: { errorCode: code } });
  });

  it.each([
    [{ reservationAmountApproved: false }],
    [{ mirrorZeroDoubleCount: undefined }],
    [{ amount: 5000000.01 }],
    [{ amount: '5e6' }],
  ])('makes no call when %p', async (override) => {
    const { http, calls } = fakeHttp(() => ({ status: 200, body: booked() }));
    const result = await run('RB-K777-TREASURY-RESERVE', { ...reserve, ...override }, deps({ kube: new FakeCluster().kube, http }));
    expect(result.status).toBe('FAILED');
    expect(calls).toHaveLength(0);
  });
});

describe('K777 payroll release', () => {
  const RAIL_CORRELATION = '6c5b4a39-2817-4f6e-9d8c-7b6a5f4e3d2c';
  const release = {
    tenantId: TENANT_ID, reservationId: 'res-1', sourceVaultId: 'VAULT-USD-01', amount: '1250.00', currency: 'USD',
    railRunbookId: 'RB-RAIL-USD-001', railCorrelationId: RAIL_CORRELATION, instructionId: 'PAY-777-1',
    debtorAccount: 'ACC-DEBTOR-1', creditorAccount: 'ACC-CREDITOR-1', creditorName: 'Payroll Beneficiary',
    clearingRail: 'SWIFT', uetr: '1f2e3d4c-5b6a-4978-8a1b-2c3d4e5f6a7b',
    beneficiaryEvidenceVerified: true, releaseApproved: true,
  };
  const reservationBody = '{"reservationId":"res-1","vaultId":"VAULT-USD-01","currency":"USD","amount":1250.00,"status":"RESERVED"}';

  function api(registerBody = '{"succeeded":true,"registrationKey":"uetr:1f2e"}') {
    return fakeHttp((method, url) => {
      if (method === 'GET' && url.endsWith('/reservations/res-1')) return { status: 200, body: reservationBody };
      if (url.endsWith('/commit') || url.endsWith('/release')) return { status: 200, body: '{}' };
      if (url.endsWith('/instructions/register')) return { status: 201, body: registerBody };
      return undefined;
    });
  }

  // Mirrors the executor store: a completed dispatch is persisted wrapped as
  // { result, approvalAcceptanceReceipt, ... }; a failed one as the bare outcome.
  const railRun = (phase: string, result: Json = { status: 'SUBMITTED', amount: '1250.00', currency: 'USD' }) =>
    jest.fn(async () => ({
      runbook_id: 'RB-RAIL-USD-001', phase,
      result: phase === 'COMPLETED' ? { result, approvalAcceptanceReceipt: { receiptId: 'r-1' } } : result,
    }));

  it('commits the hold and registers the instruction after the rail dispatched', async () => {
    const { http, calls } = api();
    const result = await run('RB-K777-PAYROLL-RELEASE', release, deps({ kube: new FakeCluster().kube, http, getRun: railRun('COMPLETED') }));
    expect(result).toMatchObject({ status: 'COMPLETED', outputs: { settlementStatus: 'PENDING' } });
    expect(calls.map((c) => `${c.method} ${c.url.split('/api/v1/')[1]}`)).toEqual([
      'GET treasury/reservations/res-1',
      'POST treasury/reservations/res-1/commit',
      'POST payments/instructions/register',
    ]);
    const registered = calls[2].body!;
    expect(registered).toContain('"amount":1250.00}');
    expect(JSON.parse(registered)).toMatchObject({
      alreadyDispatched: true, status: 'DISPATCHED', idempotencyKey: 'k777:res-1',
      dispatchEvidenceRef: `RB-RAIL-USD-001:${RAIL_CORRELATION}`, reconciliationSource: 'RB-K777-PAYROLL-RELEASE',
    });
  });

  it('releases the hold when the rail run failed', async () => {
    const { http, calls } = api();
    const result = await run('RB-K777-PAYROLL-RELEASE', release, deps({ kube: new FakeCluster().kube, http, getRun: railRun('FAILED') }));
    expect(result).toMatchObject({ status: 'FAILED', outputs: { errorCode: 'RAIL_FAILED' } });
    expect(calls.map((c) => c.url.split('/').pop())).toEqual(['res-1', 'release']);
  });

  it.each(['UNKNOWN', 'ACCEPTED'])('reconciles and never commits when the rail run is %s', async (phase) => {
    const { http, calls } = api();
    const result = await run('RB-K777-PAYROLL-RELEASE', release, deps({ kube: new FakeCluster().kube, http, getRun: railRun(phase) }));
    expect(result.status).toBe('RECONCILING');
    expect(calls.some((c) => c.url.endsWith('/commit') || c.url.endsWith('/release'))).toBe(false);
  });

  it('reconciles when the rail evidence disagrees on amount', async () => {
    const { http, calls } = api();
    const result = await run('RB-K777-PAYROLL-RELEASE', release,
      deps({ kube: new FakeCluster().kube, http, getRun: railRun('COMPLETED', { status: 'SUBMITTED', amount: '1250.01' }) }));
    expect(result).toMatchObject({ status: 'RECONCILING', outputs: { errorCode: 'RAIL_RUN_MISMATCH' } });
    expect(calls.some((c) => c.url.endsWith('/commit'))).toBe(false);
  });

  it('reconciles when registration reports failure after commit', async () => {
    const { http } = api('{"succeeded":false,"errorCode":"DB_WRITE_FAILED"}');
    const result = await run('RB-K777-PAYROLL-RELEASE', release, deps({ kube: new FakeCluster().kube, http, getRun: railRun('COMPLETED') }));
    expect(result).toMatchObject({ status: 'RECONCILING', outputs: { errorCode: 'INSTRUCTION_REGISTRATION_FAILED' } });
  });

  it.each([
    [{ railRunbookId: 'RB-UNREGISTERED-001' }, 'RAIL_NOT_REGISTERED'],
    [{ railRunbookId: 'RB-K777-TREASURY-INSTRUCT' }, 'RAIL_NOT_REGISTERED'],
    [{ uetr: 'not-a-uetr' }, 'INVALID_PARAMETER'],
    [{ uetr: undefined }, 'INVALID_PARAMETER'],
    [{ releaseApproved: false }, 'PRECONDITION_NOT_MET'],
  ])('rejects %p before touching the reservation', async (override, code) => {
    const { http, calls } = api();
    const getRun = railRun('COMPLETED');
    const result = await run('RB-K777-PAYROLL-RELEASE', { ...release, ...override }, deps({ kube: new FakeCluster().kube, http, getRun }));
    expect(result).toMatchObject({ status: 'FAILED', outputs: { errorCode: code } });
    expect(calls).toHaveLength(0);
    expect(getRun).not.toHaveBeenCalled();
  });
});
