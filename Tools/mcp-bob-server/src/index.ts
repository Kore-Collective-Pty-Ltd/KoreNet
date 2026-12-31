import { adminCaller, registerAdministration } from './administration';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { execFile } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import express from 'express';
import type { Request, Response } from 'express';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult';
import { argoRequestSchema, prepareArgoChange } from './argoOperations';
import { getArgoStatus, prepareFleetPromotion } from './operationsRuntime';
import { executionSchema, executeOperations, operationsReadiness } from './executorClient';
import { writeAudit } from './repositoryAudit';
import { auditIngress } from './ingressAudit';
import { createEntraAuth, entraAuthEnabled } from './entraAuth';
import { gatewayExecutionCaller, gatewayExecutionContext, isGatewayExecutionPrincipal, gatewayExecutionHttpAllowed } from './gatewayExecutionAuth';

type ToolDefinition = {
  key: string;
  name: string;
  category: string;
  suiteKey: string | null;
};

type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };

const SERVICE_NAME = 'mcp-bob-server';
const TENANT_ID = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const CONFIGURED_TENANT_ID = process.env['KORENET_TENANT_ID'];
const REPO_ROOT = path.resolve(process.env['BOB_REPO_ROOT'] ?? process.cwd());
const SCRIPT_PATH = path.join(REPO_ROOT, 'Scripts', 'Invoke-KoreNetVerificationSuite.ps1');
const RECEIPT_DIR = path.join(REPO_ROOT, 'receipts');
const PWSH = process.env['BOB_PWSH'] ?? 'pwsh';
const RUN_TIMEOUT_MS = Number.parseInt(process.env['BOB_VERIFY_TIMEOUT_MS'] ?? '180000', 10);
const PORT = Number.parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

const categories: Record<string, ReadonlyArray<[string, string | null]>> = {
  authorizedRunbookWriteAccess: [
    ['Authorized Runbook Write Access', null],
    ['KoreNet Runbook Registration Tool', null],
  ],
  coreVerification: [
    ['Run System Verification', null],
    ['Deployment Verification', 'deployment-verification'],
    ['Publication Verification', 'publication-verification'],
    ['DNS / SSL Verification', 'dns-ssl-verification'],
    ['Site Health', 'site-health'],
    ['API Health', 'api-health'],
    ['Platform Replacement Validation', null],
    ['503 Diagnostic', null],
    ['Routing Verification', null],
  ],
  searchAndAudit: [
    ['Global Search Verification', 'global-search-verify'],
    ['Search Bar Visibility', 'search-bar-visibility'],
    ['Search Catalog Export', 'search-catalog-export'],
    ['Search Index Health', 'search-index-health'],
    ['Search Result Validator', 'search-result-validator'],
    ['Query Audit Logger', 'query-audit-logger'],
    ['Correlation ID Tracker', 'correlation-id-tracker'],
  ],
  pipeline: [
    ['queryFleet', null],
    ['getAgentStatus', null],
    ['routeToAgent', null],
    ['fabric-proxy-mcp', null],
    ['runbook-executor', null],
    ['EventBus', null],
    ['Receipt / Audit / Correlation tracking tools', null],
    ['Agent Evidence Collector', 'agent-evidence-collector'],
    ['Agent Verification Reporter', 'agent-verification-reporter'],
  ],
  kcm1Payroll: [
    ['KCM1 Health', 'kcm1-health'],
    ['Payroll Dependency', null],
    ['Payroll Readiness', 'payroll-readiness'],
    ['Employee Record Checker', 'employee-record-checker'],
    ['Benefits Link Checker', 'benefits-link-checker'],
    ['Mailer Readiness', null],
    ['Payroll Receipt/Audit', 'query-audit-logger'],
  ],
  treasuryAndSettlement: [
    ['Treasury Status Tool', 'treasury-status'],
    ['Settlement Validation', 'settlement-validation'],
    ['Escrow Validation', 'escrow-validation'],
    ['Treasury File Count', 'treasury-file-count'],
    ['Treasury Migration Tracker', 'treasury-migration'],
    ['Chain Continuity Tool', 'chain-continuity'],
    ['Reconciliation Record Viewer', null],
    ['Settlement Confirmation Viewer', null],
    ['Settlement Receipt Viewer', null],
    ['Treasury Ledger Export Viewer', null],
    ['Source Of Funds Evidence Viewer', null],
    ['NCD Instrument Validator', 'ncd-instrument-validator'],
    ['Bryan Format Validator', null],
    ['Orphan Record Detector', null],
  ],
  identityIntegrity: [
    ['Kore ID Freeze Enforcement', null],
    ['Kore ID Duplicate Detector', null],
    ['Core ID Mapper', null],
    ['Core ID Orphan Detector', null],
    ['Identity Migration Blocker', null],
  ],
  fabricAndData: [
    ['PostgreSQL MCP Read Access', null],
    ['Fabric Gateway', 'fabric-integration'],
    ['Fabric Workspace Health', 'fabric-workspace-health'],
    ['Pipeline Health', 'pipeline-health'],
    ['Lakehouse/Warehouse Checker', null],
    ['Semantic Model Checker', null],
    ['Dashboard Validator', 'dashboard-validator'],
    ['Frontend/Backend Fabric Integration', 'fabric-integration'],
  ],
  bankingVerification: [
    ['Bank Statement Viewer', null],
    ['Bank Originated Confirmation Viewer', null],
    ['UETR Trace Lookup', null],
    ['ISO20022 Confirmation Viewer', null],
    ['SWIFT Confirmation Viewer', null],
    ['RTGS/SAMOS Confirmation Viewer', null],
  ],
  securityCompliance: [
    ['Role Verification', 'role-verification'],
    ['Bryan Super Admin', null],
    ['MFA/Session', null],
    ['Access Logs', null],
    ['DNS Hijack Detector', null],
    ['KYC/AML Status', 'kyc-aml-status'],
    ['Privacy Checker', 'privacy-checker'],
    ['Sensitive Card Data Checker', null],
  ],
  researchAndMarkets: [
    ['Euroclear Research', null],
    ['Bloomberg Research', null],
    ['ABN AMRO Verification', null],
    ['Instrument Statement Viewer', null],
    ['Trading Signal Connectivity', null],
  ],
  agentOperations: [
    ['Agent Assignment', null],
    ['Agent Status Monitor', 'agent-status-monitor'],
    ['Agent Evidence Collector', 'agent-evidence-collector'],
    ['Agent Repair Logger', null],
    ['Agent Verification Reporter', 'agent-verification-reporter'],
    ['Missing Tool Requester', null],
  ],
  crm: [
    ['CRM Record Viewer', null],
    ['CRM Approval Status', null],
    ['CRM Workflow Status', null],
    ['CRM Audit Reference Lookup', null],
  ],
};

const requiredEvidence = [
  'Receipt ID',
  'Audit ID',
  'Correlation ID',
  'Bank Confirmation',
  'Settlement Confirmation',
  'Settlement Receipt',
  'Treasury Ledger Export',
  'Source Of Funds Evidence',
] as const;

function slug(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');
}

const tools: ToolDefinition[] = Object.entries(categories).flatMap(([category, entries]) =>
  entries.map(([name, suiteKey]) => ({ key: `${category}.${slug(name)}`, name, category, suiteKey })),
);
const toolsByKey = new Map(tools.map((definition) => [definition.key, definition]));

const hubBackings: Record<string, { type: 'MCP_HUB' | 'OPENAPI'; server: string; tools: string[]; access: 'READ' | 'GATED_WRITE' | 'MIXED' }> = {
  'coreVerification.platform-replacement-validation': { type: 'MCP_HUB', server: 'verification-mcp', tools: ['verify_platformReplacementValidationReport'], access: 'READ' },
  'pipeline.queryfleet': { type: 'OPENAPI', server: 'api.korenet.cloud', tools: ['queryFleet'], access: 'READ' },
  'pipeline.getagentstatus': { type: 'OPENAPI', server: 'api.korenet.cloud', tools: ['getAgentStatus'], access: 'READ' },
  'pipeline.routetoagent': { type: 'OPENAPI', server: 'api.korenet.cloud', tools: ['routeToAgent'], access: 'GATED_WRITE' },
  'pipeline.fabric-proxy-mcp': { type: 'MCP_HUB', server: 'fabric-proxy-mcp', tools: ['fabric_query', 'fabric_execute', 'fabric_confirmRoute', 'fabric_sqlExecute'], access: 'MIXED' },
  'pipeline.runbook-executor': { type: 'MCP_HUB', server: 'runbook-mcp', tools: ['runbooks_listRegistered', 'runbooks_execute'], access: 'MIXED' },
  'pipeline.eventbus': { type: 'MCP_HUB', server: 'eventbus-mcp', tools: ['eventbus_peek', 'eventbus_receive', 'eventbus_complete', 'eventbus_abandon', 'eventbus_deadletter', 'eventbus_publish'], access: 'MIXED' },
  'pipeline.receipt-audit-correlation-tracking-tools': { type: 'MCP_HUB', server: 'verification-mcp', tools: ['verify_getReceipt', 'verify_run'], access: 'READ' },
};

function log(correlationId: string, severity: 'LOW' | 'HIGH' | 'CRITICAL', message: string, data?: unknown): void {
  process.stderr.write(`${JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, data })}\n`);
}

function result(payload: unknown) {
  return { content: [{ type: 'text' as const, text: JSON.stringify(payload) }] };
}

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, repoRoot: REPO_ROOT, scriptPath: SCRIPT_PATH, timestamp: new Date().toISOString() }));
app.get('/readyz', async (_req, res) => {
  const correlationId = randomUUID();
  try {
    await fs.access(SCRIPT_PATH);
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch (error: unknown) {
    return res.status(503).json({ status: 'not ready', reason: `verification suite not found at ${SCRIPT_PATH}: ${error instanceof Error ? error.message : String(error)}`, correlationId });
  }
});

function runPwsh(args: string[]): Promise<{ stdout: string; stderr: string; code: number }> {
  return new Promise((resolve) => {
    execFile(PWSH, args, { cwd: REPO_ROOT, timeout: RUN_TIMEOUT_MS, windowsHide: true, maxBuffer: 16 * 1024 * 1024 }, (error, stdout, stderr) => {
      const code = error && typeof (error as { code?: unknown }).code === 'number' ? (error as { code: number }).code : error ? 1 : 0;
      resolve({ stdout: stdout ?? '', stderr: stderr ?? '', code });
    });
  });
}

async function runSuite(suiteKeys: string[], query?: string): Promise<unknown> {
  const args = ['-NoProfile', '-File', SCRIPT_PATH, '-Only', [...new Set(suiteKeys)].join(',')];
  if (query) args.push('-Query', query);
  const execution = await runPwsh(args);
  const receiptId = execution.stdout.match(/RCPT-KRN-\d{4}-VS\d{6,}/)?.[0];
  if (!receiptId) throw new Error(`verification suite did not emit a receipt (exit ${execution.code}): ${(execution.stderr || execution.stdout).slice(-500)}`);
  return JSON.parse(await fs.readFile(path.join(RECEIPT_DIR, `${receiptId}.json`), 'utf8'));
}

function createServer(): McpServer {
  const server = new McpServer({ name: SERVICE_NAME, version: '1.1.0' });
  registerAdministration(server, TENANT_ID, log);
  // SDK tool schemas are runtime-validated by Zod. Erase the deeply recursive
  // generic overload here to keep TypeScript from consuming gigabytes of heap.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const registerTool = server.tool.bind(server) as (...args: any[]) => unknown;

  registerTool(
    'bob_listVerificationTools',
    'List Bob The Builder verification capabilities, suite-backed availability, and required evidence. Read-only.',
    { tenantId: z.literal(TENANT_ID), category: z.string().optional(), correlationId: z.string().uuid().optional() },
    async ({ tenantId, category, correlationId }: { tenantId: string; category?: string; correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      const selected = category ? tools.filter((definition) => definition.category === category) : tools;
      log(corrId, 'LOW', 'bob_listVerificationTools', { tenantId, category, count: selected.length });
      return result({
        tenantId,
        correlationId: corrId,
        readOnly: true,
        count: selected.length,
        tools: selected.map((definition) => {
          const backing = hubBackings[definition.key];
          return {
            ...definition,
            availability: definition.suiteKey ? 'SUITE_BACKED' : backing ? 'HUB_BACKED' : 'DISCOVERY_REQUIRED',
            backing: backing ?? null,
          };
        }),
        requiredEvidence,
      });
    },
  );

  registerTool(
    'bob_runVerification',
    'Run selected suite-backed Bob verification checks. Unsupported checks are returned as UNAVAILABLE and never represented as passing.',
    {
      tenantId: z.literal(TENANT_ID),
      toolKeys: z.array(z.string()).min(1).max(100),
      query: z.string().max(200).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ tenantId, toolKeys, query, correlationId }: { tenantId: string; toolKeys: string[]; query?: string; correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      try {
        const unknown = toolKeys.filter((key) => !toolsByKey.has(key));
        if (unknown.length) throw new Error(`unknown Bob verification tool key(s): ${unknown.join(', ')}`);
        const selected = toolKeys.map((key) => toolsByKey.get(key)!);
        const suiteBacked = selected.filter((definition) => definition.suiteKey !== null);
        const hubBacked = selected.filter((definition) => definition.suiteKey === null && hubBackings[definition.key]).map((definition) => ({ key: definition.key, name: definition.name, status: 'AVAILABLE_VIA_HUB', backing: hubBackings[definition.key] }));
        const unavailable = selected.filter((definition) => definition.suiteKey === null && !hubBackings[definition.key]).map((definition) => ({ key: definition.key, name: definition.name, status: 'UNAVAILABLE', reason: 'No authoritative read-only probe or hub binding is registered' }));
        const receipt = suiteBacked.length ? await runSuite(suiteBacked.map((definition) => definition.suiteKey!), query) : null;
        log(corrId, 'LOW', 'bob_runVerification', { tenantId, requested: toolKeys.length, suiteBacked: suiteBacked.length, hubBacked: hubBacked.length, unavailable: unavailable.length });
        return result({ tenantId, correlationId: corrId, readOnly: true, receipt, hubBacked, unavailable });
      } catch (error: unknown) {
        const message = error instanceof Error ? error.message : String(error);
        log(corrId, 'HIGH', 'bob_runVerification failed', { message, toolKeys });
        return createToolFailureResult('bob_runVerification', corrId, { tenantId, readOnly: true, toolKeys }, error);
      }
    },
  );

  registerTool(
    'bob_validateEvidence',
    'Validate presence of required verification evidence fields. This checks completeness only, not authenticity or financial truth.',
    {
      tenantId: z.literal(TENANT_ID),
      evidence: z.record(z.unknown()),
      required: z.array(z.enum(requiredEvidence)).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ tenantId, evidence, required, correlationId }: { tenantId: string; evidence: Record<string, unknown>; required?: Array<(typeof requiredEvidence)[number]>; correlationId?: string }) => {
      const corrId = correlationId ?? randomUUID();
      const expected = required ?? [...requiredEvidence];
      const missing = expected.filter((field) => evidence[field] === undefined || evidence[field] === null || evidence[field] === '');
      log(corrId, 'LOW', 'bob_validateEvidence', { tenantId, expected: expected.length, missing: missing.length });
      return result({ tenantId, correlationId: corrId, status: missing.length ? 'INCOMPLETE' : 'COMPLETE', authenticityVerified: false, expected, missing });
    },
  );

  registerTool(
    'bob_prepareRunbookRegistration',
    'Build a governed runbook registration package. This does not modify the approved registry or execute a runbook; writes remain gated through runbook-mcp.',
    {
      tenantId: z.literal(TENANT_ID),
      runbookId: z.string().regex(/^RB-[A-Z0-9][A-Z0-9-]*$/),
      name: z.string().min(1).max(160),
      description: z.string().min(1).max(2000),
      scriptPath: z.string().min(1),
      risk: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']),
      parametersSchema: z.record(z.unknown()).default({}),
      correlationId: z.string().uuid().optional(),
    },
    async (args: {
      tenantId: string;
      runbookId: string;
      name: string;
      description: string;
      scriptPath: string;
      risk: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
      parametersSchema: Record<string, unknown>;
      correlationId?: string;
    }) => {
      const corrId = args.correlationId ?? randomUUID();
      const confirmationPhrase = `CONFIRM RUNBOOK EXECUTION: ${args.runbookId}`;
      log(corrId, 'LOW', 'bob_prepareRunbookRegistration', { tenantId: args.tenantId, runbookId: args.runbookId, executed: false });
      return result({
        tenantId: args.tenantId,
        correlationId: corrId,
        status: 'PROPOSED',
        registered: false,
        executed: false,
        registration: {
          id: args.runbookId,
          name: args.name,
          description: args.description,
          scriptPath: args.scriptPath,
          risk: args.risk,
          requiresConfirmation: true,
          parametersSchema: args.parametersSchema,
        },
        executionGate: {
          tool: 'runbooks_execute',
          confirmationPhrase,
          pnrPreflightRequired: true,
          approvalEnvelopeRequired: true,
          approvalEnvelopeAlgorithm: 'RS256',
          approvalEnvelopeBindings: ['runbookId', 'correlationId', 'parametersSha256', 'nonce', 'issuedAt', 'expiresAt', 'authorityId', 'authorityRole', 'sourceChannel'],
        },
        nextStep: 'Review and register this package in the approved runbook-executor source, then invoke runbooks_execute only after all gates pass.',
      });
    },
  );

  registerTool('bob_auditRepository', 'Audit tracked source for missing project references and explicit incomplete-code markers. Writes a local report; does not change source or infer production failures.',
    { tenantId: z.literal(TENANT_ID), correlationId: z.string().uuid() },
    async ({ tenantId, correlationId }: { tenantId: string; correlationId: string }) => {
      try {
        const report = await writeAudit(REPO_ROOT);
        log(correlationId, 'LOW', 'bob_auditRepository', { tenantId, summary: report.summary });
        return result({ tenantId, correlationId, reportPath: report.reportPath, summary: report.summary, limitations: report.limitations, findings: report.findings.slice(0, 50), fullReportAvailable: true });
      } catch (error) {
        log(correlationId, 'HIGH', 'Repository audit failed', { tenantId });
        return createToolFailureResult('bob_auditRepository', correlationId, { tenantId }, error);
      }
    });

  registerTool('bob_auditIngress', 'Read ingress ownership, service ports and endpoint readiness across akskoreneet. Never disables authentication or mutates routes.',
    { tenantId: z.literal(TENANT_ID), correlationId: z.string().uuid() },
    async ({ tenantId, correlationId }: { tenantId: string; correlationId: string }) => {
      try {
        const report = await auditIngress();
        log(correlationId, 'LOW', 'bob_auditIngress', { tenantId, routes: report.routes.length, overlaps: report.overlaps.length });
        return result({ tenantId, correlationId, ...report });
      } catch (error) {
        log(correlationId, 'HIGH', 'Ingress audit failed', { tenantId });
        return createToolFailureResult('bob_auditIngress', correlationId, { tenantId }, error);
      }
    });

  registerTool('bob_getArgoStatus', 'Read both Argo controllers and all application revision fingerprints. No mutations.',
    { tenantId: z.literal(TENANT_ID), correlationId: z.string().uuid() },
    async ({ tenantId, correlationId }: { tenantId: string; correlationId: string }) => {
      try {
        const snapshot = await getArgoStatus();
        log(correlationId, 'LOW', 'bob_getArgoStatus', { tenantId });
        return result({ tenantId, correlationId, ...snapshot });
      } catch (error) {
        log(correlationId, 'HIGH', 'Argo discovery failed', { tenantId });
        return createToolFailureResult('bob_getArgoStatus', correlationId, { tenantId }, error);
      }
    });

  registerTool('bob_prepareArgoChange', 'Prepare fixed controller suspension or restoration using a fresh snapshot. Does not execute.',
    { tenantId: z.literal(TENANT_ID), correlationId: z.string().uuid(), change: argoRequestSchema },
    async ({ tenantId, correlationId, change }: { tenantId: string; correlationId: string; change: unknown }) => {
      const proposal = prepareArgoChange(change, correlationId);
      log(correlationId, 'LOW', 'bob_prepareArgoChange', { tenantId, executed: false });
      return result({ tenantId, ...proposal });
    });

  registerTool('bob_prepareFleetPromotion', 'Resolve latest main to an immutable SHA, inventory discovered workloads, and prepare the registered umbrella release. Report unsupported targets; never claim full fleet coverage.',
    { tenantId: z.literal(TENANT_ID), correlationId: z.string().uuid() },
    async ({ tenantId, correlationId }: { tenantId: string; correlationId: string }) => {
      try {
        const proposal = await prepareFleetPromotion(correlationId);
        log(correlationId, 'LOW', 'bob_prepareFleetPromotion', { tenantId, executed: false });
        return result({ tenantId, ...proposal });
      } catch (error) {
        log(correlationId, 'HIGH', 'Promotion discovery failed', { tenantId });
        return createToolFailureResult('bob_prepareFleetPromotion', correlationId, { tenantId }, error);
      }
    });

  registerTool('bob_getOperationsReadiness', 'Check executor credential-file bindings and actual executable registrations. Does not execute or satisfy PNR or approval gates.',
    { tenantId: z.literal(TENANT_ID), correlationId: z.string().uuid() },
    async ({ tenantId, correlationId }: { tenantId: string; correlationId: string }) => {
      try {
        const readiness = await operationsReadiness();
        log(correlationId, readiness.ready ? 'LOW' : 'HIGH', 'bob_getOperationsReadiness', { tenantId, ready: readiness.ready });
        return result({ tenantId, correlationId, ...readiness });
      } catch (error) {
        log(correlationId, 'HIGH', 'Operations readiness failed', { tenantId });
        return createToolFailureResult('bob_getOperationsReadiness', correlationId, { tenantId }, error);
      }
    });

  registerTool('bob_executeGatewayOperations', 'Execute an independently signed, exact-scope operational runbook from the dedicated gateway workload only. Existing executor PNR, approval, nonce, registry and audit controls apply.',
    { tenantId: z.literal(TENANT_ID), request: executionSchema },
    async ({ tenantId, request: execution }: { tenantId: string; request: z.infer<typeof executionSchema> }) => {
      if (gatewayExecutionContext.getStore()?.allowed !== true || process.env.BOB_GATEWAY_EXECUTION_ENABLED !== 'true') {
        return result({ tenantId, correlationId: execution.correlationId, status: 'BLOCKED', executionAttempted: false });
      }
      try {
        log(execution.correlationId, 'LOW', 'bob_executeGatewayOperations forwarding', { tenantId, runbookId: execution.runbookId });
        return result({ tenantId, correlationId: execution.correlationId, executorResult: await executeOperations(execution) });
      } catch {
        return result({ tenantId, correlationId: execution.correlationId, status: 'UNKNOWN', automaticRetry: false });
      }
    });

  registerTool('bob_executeOperations', 'Forward a signed Argo control or umbrella promotion request to the registered executor. All executor approval, PNR and audit gates apply. Never retries uncertain execution.',
    { tenantId: z.literal(TENANT_ID), request: executionSchema },
    async ({ tenantId, request: execution }: { tenantId: string; request: z.infer<typeof executionSchema> }) => {
      try {
        if (gatewayExecutionContext.getStore()?.gatewayPrincipal) {
          return result({tenantId,correlationId:execution.correlationId,status:'BLOCKED',executionAttempted:false});
        }
        log(execution.correlationId, 'LOW', 'bob_executeOperations forwarding', { tenantId, runbookId: execution.runbookId });
        return result({ tenantId, correlationId: execution.correlationId, executorResult: await executeOperations(execution) });
      } catch (error) {
        log(execution.correlationId, 'HIGH', 'bob_executeOperations failed before forwarding', { tenantId });
        return createToolFailureResult('bob_executeOperations', execution.correlationId, { tenantId }, error);
      }
    });

  return server;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) return body.some(isInitializeRequestBody);
  if (body === null || typeof body !== 'object') return false;
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(sessions: Map<string, StatefulMcpSession>, req: Request, res: Response): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;
  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => randomUUID(),
      onsessioninitialized: (id: string): void => { sessions.set(id, { server, transport }); },
      onsessionclosed: (id: string): void => { sessions.delete(id); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try {
      await server.connect(transport);
    } catch {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null });
      return;
    }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

async function main(): Promise<void> {
  if (CONFIGURED_TENANT_ID !== undefined && CONFIGURED_TENANT_ID !== TENANT_ID) {
    throw new Error(`KORENET_TENANT_ID does not match the canonical KoreNet tenant ${TENANT_ID}`);
  }
  // Bind the health port ONLY in HTTP mode. The hub spawns this server over stdio,
  // where stdout is the JSON-RPC channel and a fixed port would be contended.
  if (process.env['MCP_HTTP_ENABLED'] === 'true') {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    if (entraAuthEnabled()) {
      app.use('/mcp', createEntraAuth());
      log('startup', 'LOW', 'Entra bearer auth enabled on /mcp', { tenantId: TENANT_ID });
    } else {
      log('startup', 'HIGH', 'Entra bearer auth NOT enabled on /mcp - set ENTRA_TENANT_ID + ENTRA_AUDIENCE', { tenantId: TENANT_ID });
    }
    app.all('/mcp', async (req, res, next) => {
      try {
        const claims = (req as Request & { entra?: unknown }).entra;
        const gatewayAllowed = entraAuthEnabled() && gatewayExecutionCaller(claims);
        const gatewayPrincipal = isGatewayExecutionPrincipal(claims);
        if (!gatewayExecutionHttpAllowed(req.body,gatewayAllowed,gatewayPrincipal)) {
          res.status(403).json({jsonrpc:'2.0',error:{code:-32001,message:'Execution identity not authorized'},id:null});
          return;
        }
        await adminCaller.run(entraAuthEnabled() ? claims : undefined, () =>
          gatewayExecutionContext.run({allowed:gatewayAllowed,gatewayPrincipal}, () => handleMcpHttpRequest(sessions, req, res)));
      } catch (error: unknown) { next(error); }
    });
    app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT} (MCP HTTP at /mcp)`, { tenantId: TENANT_ID, repoRoot: REPO_ROOT, scriptPath: SCRIPT_PATH }));
  } else {
    const server = createServer();
    await server.connect(new StdioServerTransport());
  }
  log('startup', 'LOW', `${SERVICE_NAME} started`, { repoRoot: REPO_ROOT, scriptPath: SCRIPT_PATH });
}

main().catch((error: unknown) => {
  log('startup', 'CRITICAL', 'Fatal startup error', { message: error instanceof Error ? error.message : String(error) });
  process.exit(1);
});
