import { AsyncLocalStorage } from 'node:async_hooks';
import { readFile } from 'node:fs/promises';
import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import { canonicalHash } from './argoOperations';
import { resolveLatestMain, runReadOnlyKubectl } from './operationsRuntime';
import { gpuInventory, gpuOperator, maintenance } from './gpuAdministration';
import { gatewayHub, gatewayOAuth } from './gatewayValidation';
import { report } from './adminData';

export const adminCaller = new AsyncLocalStorage<unknown>();
const areas = ['Gpu', 'Pipeline', 'Corridor', 'Correspondent', 'Gateway'] as const;
type Area = typeof areas[number];

export function authorized(claims: unknown, tenant: string, area: Area, prepare: boolean) {
  const parsed = z.object({ tid: z.literal(tenant), oid: z.string().uuid(), exp: z.number().int(),
    roles: z.array(z.string()).optional(), scp: z.string().optional() }).safeParse(claims);
  if (!parsed.success || parsed.data.exp <= Math.floor(Date.now() / 1000)) return false;
  const grants = parsed.data.scp === undefined ? parsed.data.roles : parsed.data.scp.split(' ');
  const prefix = 'KoreNet.Bob.' + area + '.';
  return grants?.includes(prefix + 'Prepare') === true || (!prepare && grants?.includes(prefix + 'Read') === true);
}

const currency = z.string().regex(/^[A-Z]{3}$/);
const route = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9._:-]{0,95}$/);
const amount = z.string().regex(/^(0|[1-9]\d{0,17})(\.\d{1,8})?$/);
const build = 'RB-GLOBALPIPELINES-IMAGE-BUILD-001';
const classify = 'RB-BANK-PAIRING-NOSTRO-CLASSIFY-001';
const rescore = 'RB-CORRIDOR-RESCORE-001';

function proposal(runbookId: string, parameters: object) {
  return { status: 'PROPOSED', runbookId, parameters, signed: false, registrationVerified: false,
    requiredChecks: ['live registration', 'operator entitlement', 'PNR', 'exact confirmation', 'signed approval'] };
}

export async function pipelineDeployments(run = runReadOnlyKubectl) {
  const targets = ['korepipeline', 'koresettle'];
  const results = await Promise.all(targets.map(async name => {
    const data = await run(['get', 'deployment.apps', name, '-n', 'default', '--ignore-not-found', '-o', 'json']);
    if (!data.trim()) return { name, status: 'NOT_FOUND' };
    const item = z.object({
      metadata: z.object({ name: z.literal(name), namespace: z.literal('default'), generation: z.number() }),
      spec: z.object({ replicas: z.number().int().nonnegative(), template: z.object({ spec: z.object({
        containers: z.array(z.object({ name: z.string(), image: z.string() })),
      }) }) }),
      status: z.object({ observedGeneration: z.number().optional(), availableReplicas: z.number().optional(),
        replicas: z.number().optional(), updatedReplicas: z.number().optional() }).default({}),
    }).parse(JSON.parse(data));
    const { spec, status, metadata } = item;
    const converged = spec.replicas > 0 && status.observedGeneration === metadata.generation &&
      status.replicas === spec.replicas && status.updatedReplicas === spec.replicas &&
      status.availableReplicas === spec.replicas;
    return { name, status: converged ? 'CONVERGED' : 'CHECK_ROLLOUT', desired: spec.replicas,
      available: status.availableReplicas ?? 0, containers: spec.template.spec.containers };
  }));
  return { namespace: 'default', deployments: results, transactionProcessingVerified: false };
}

export async function pipelineRuns(sha: string, fetcher = fetch, tokenFile = process.env.BOB_GITHUB_TOKEN_FILE) {
  if (!tokenFile) throw new Error('GitHub credential unavailable');
  const token = (await readFile(tokenFile, 'utf8')).trim();
  if (!token || /[\r\n]/.test(token)) throw new Error('Invalid GitHub credential');
  const head = z.string().regex(/^[0-9a-f]{40}$/).parse(sha);
  const url = 'https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/actions/runs?per_page=100&head_sha=' + head;
  const response = await fetcher(url, { headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json' },
    signal: AbortSignal.timeout(15000), redirect: 'error' });
  if (!response.ok) throw new Error('Workflow discovery unavailable');
  const data = z.object({ total_count: z.number().int().nonnegative(), workflow_runs: z.array(z.object({
    id: z.number(), name: z.string().nullable(), head_sha: z.literal(head), status: z.string(),
    conclusion: z.string().nullable(), updated_at: z.string() })) }).parse(await response.json());
  return { head, runs: data.workflow_runs, partial: data.total_count !== data.workflow_runs.length };
}

export async function routes(correlationId: string, code?: string, read = report) {
  const [fabric, crm] = await Promise.all([read('corridors', correlationId, code), read('links', correlationId, code)]);
  return { fabric, crm, fabricEvidence: fabric.length === 0 ? 'NO_MATCH' : 'REGISTRY_ONLY',
    notice: 'CRM links do not verify routing, funding or bank acceptance.' };
}

export async function classification(correlationId: string, expected: number, read = report) {
  const rows = await read('classify', correlationId);
  if (rows.length !== 1 || !expected || rows[0].eligible !== expected) throw new Error('Eligible count changed');
  return proposal(classify, { expectedRowCount: expected, execute: false, executionIntentObject: {
    runbookId: classify, requestedAction: 'CLASSIFY_UNTYPED_NOSTRO_BANK_PAIRINGS',
    verificationOnly: false, movesMoney: false, financialExecution: false } });
}

export function registerAdministration(server: McpServer, tenant: string,
  log: (id: string, severity: 'HIGH' | 'LOW', operation: string, data: object) => void) {
  const base = { tenantId: z.literal(tenant), correlationId: z.string().uuid() };
  // Bob and the SDK pin different Zod v3 declarations. Keep runtime strict parsing on both sides.
  const register = server.registerTool.bind(server) as unknown as (
    name: string, config: { description: string; inputSchema: z.AnyZodObject; annotations: { readOnlyHint: true } },
    handler: (input: unknown) => Promise<{ isError: boolean; content: { type: 'text'; text: string }[] }>
  ) => void;
  function tool<T extends z.ZodRawShape>(name: string, description: string, area: Area, prepare: boolean,
    shape: T, perform: (args: z.infer<z.ZodObject<T>> & { correlationId: string }) => Promise<object>) {
    const schema = z.object({ ...base, ...shape }).strict();
    register(name, { description, inputSchema: schema, annotations: { readOnlyHint: true } },
      async (raw: unknown) => {
        const input = schema.parse(raw);
        const id = base.correlationId.parse(input.correlationId);
        const reply = (payload: object, isError = false) => ({ isError,
          content: [{ type: 'text' as const, text: JSON.stringify({ tenantId: tenant, correlationId: id,
            operation: name, executed: false, ...payload }) }] });
        if (!authorized(adminCaller.getStore(), tenant, area, prepare)) {
          log(id, 'HIGH', name, { status: 'DENIED' });
          return reply({ status: 'DENIED', area }, true);
        }
        try {
          const output = await perform({ ...z.object(shape).parse(raw), correlationId: id });
          const evidenceSha256 = canonicalHash({ tenant, id, name, output });
          log(id, 'LOW', name, { evidenceSha256, executed: false });
          return reply({ observedAt: new Date().toISOString(), evidenceSha256, ...output });
        } catch {
          log(id, 'HIGH', name, { status: 'BLOCKED' });
          return reply({ status: 'BLOCKED', reason: 'Source unavailable, invalid response or unmet change precondition' }, true);
        }
      });
  }

  tool('bob_validateGatewayOAuth', 'Check public OAuth metadata, PKCE and the unauthenticated MCP challenge.', 'Gateway', false,
    {}, () => gatewayOAuth());
  tool('bob_validateMcpHub', 'Check a dedicated delegated session, hub palette and gateway catalogue without downstream execution.', 'Gateway', false,
    {}, args => gatewayHub(args.correlationId));
  tool('bob_getNvidiaGpuInventory', 'Inspect NVIDIA GPU, MIG and shared Kubernetes capacity.', 'Gpu', false,
    {}, () => gpuInventory());
  tool('bob_getNvidiaGpuOperator', 'Check NVIDIA daemonset rollout and device plugin presence.', 'Gpu', false,
    {}, () => gpuOperator());
  tool('bob_prepareNvidiaGpuMaintenance', 'Prepare a UID and version bound node scheduling patch. No drain or mutation.', 'Gpu', true,
    { node: z.string().regex(/^[a-z0-9][a-z0-9.-]{0,252}$/), uid: z.string().uuid(), cordon: z.boolean() },
    args => maintenance(args.node, args.uid, args.cordon));
  tool('bob_getPaymentPipelineDeployments', 'Inspect korepipeline and koresettle deployment images and rollout state.', 'Pipeline', false,
    {}, () => pipelineDeployments());
  tool('bob_getPipelineRuns', 'Inspect GitHub Actions for the current KoreNet main commit.', 'Pipeline', false,
    {}, async () => pipelineRuns(await resolveLatestMain()));
  tool('bob_getPipelineStages', 'Count CRM pipeline deals by stage type and status without customer information.', 'Pipeline', false,
    {}, async a => ({ groups: await report('pipeline', a.correlationId) }));
  tool('bob_preparePipelineBuild', 'Prepare the build-only runbook at the observed main SHA, without deploying.', 'Pipeline', true,
    {}, async () => proposal(build, { sourceSha: await resolveLatestMain(), execute: false, executionIntentObject: {
      runbookId: build, requestedAction: 'BUILD_GLOBALPIPELINES_IMAGES', verificationOnly: false, movesMoney: false,
      financialExecution: false, deploymentPerformed: false } }));
  tool('bob_getCorridorAdministration', 'Inspect Fabric restrictions and CRM corridor links separately.', 'Corridor', false,
    { code: route.optional() }, a => routes(a.correlationId, a.code));
  tool('bob_prepareCorridorRescore', 'Prepare an offline rescore only. No event publication or activation.', 'Corridor', true,
    { code: route, liquidityAvailable: amount, liquidityRequired: amount.refine(s => /[1-9]/.test(s)) }, async a => {
      const { fabric, crm } = await routes(a.correlationId, a.code);
      if (fabric.length > 1 || (!fabric.length && crm.length !== 1) ||
        fabric.some(r => r.prohibited !== 0 || r.protectedRoute !== false)) throw new Error('Restricted or ambiguous route');
      return { ...proposal(rescore, { dryRun: true, approvedExecution: false,
        corridors: [{ corridor: a.code, liquidityAvailable: a.liquidityAvailable, liquidityRequired: a.liquidityRequired }] }),
        source: fabric.length ? 'FABRIC' : 'CRM_ONLY', liquidityEvidence: 'CALLER_SUPPLIED' };
    });
  tool('bob_getNostroVostroCoverage', 'Group nostro and vostro records by source, status and currency. No balances.', 'Correspondent', false,
    { currency: currency.optional() }, async a => ({ groups: await report('positions', a.correlationId, a.currency),
      scope: 'Independent inventories only. No inferred linkage or ownership.' }));
  tool('bob_getNostroVostroReconciliation', 'Identify missing reference counts and match status by currency.', 'Correspondent', false,
    { currency: currency.optional() }, async a => ({ groups: await report('reconciliation', a.correlationId, a.currency),
      settlementVerified: false }));
  tool('bob_getNostroClassificationScope', 'Count untyped bank pairings explicitly marked nostro across all currencies.', 'Correspondent', false,
    {}, async a => ({ scope: await report('classify', a.correlationId) }));
  tool('bob_prepareNostroClassification', 'Prepare the count-bound nostro classification review. No vostro inference.', 'Correspondent', true,
    { expectedRowCount: z.number().int().positive().safe() }, a => classification(a.correlationId, a.expectedRowCount));
  tool('bob_prepareNostroVostroReview', 'Prepare a currency-specific exception review without changing accounts or posting.', 'Correspondent', true,
    { currency }, async a => {
      const groups = await report('reconciliation', a.correlationId, a.currency);
      return { currency: a.currency, status: groups.length ? 'REVIEW_REQUIRED' : 'NO_EVIDENCE',
        groups, executorBound: false, settlementVerified: false };
    });
}
