/**
 * KoreNet MCP Verification Server
 *
 * Exposes the **KoreNet Verification Suite** over MCP as read-only tools. It does NOT
 * re-implement the probes — it reuses the single source of truth
 * `Scripts/Invoke-KoreNetVerificationSuite.ps1` (avoid-duplication), shelling out with
 * `-Only <keys>` and returning the emitted RCPT receipt (continue-the-chain).
 *
 * Contract (matches GO-TIME operating rules):
 *   - READ-ONLY: the underlying script only does curl GET/HEAD, `kubectl get`, `az show/list`.
 *     No writes, deploys, runbooks, or fund movement. This server adds no new authority.
 *   - DISCOVERY-BEFORE-REQUEST / EVIDENCE-BEFORE-REPRESENTATION are enforced by the script.
 *   - Local stdio server (host has pwsh + kubectl + curl), mirroring skills-mcp / testing-mcp.
 */

import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import express from 'express';
import type { Request, Response } from 'express';
import { execFile } from 'node:child_process';
import { createHash, randomUUID as uuidv4 } from 'node:crypto';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { z } from 'zod';
import { createToolFailureResult } from './toolFailureResult.js';

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type StatefulMcpSession = { server: McpServer; transport: StreamableHTTPServerTransport };

const SERVICE_NAME = 'mcp-verification-server';
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);
const ERROR_TOPIC = 'korenet-infrastructure-errors';
const SERVICE_BUS_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const REPO_ROOT = path.resolve(process.env['VERIFY_REPO_ROOT'] ?? process.cwd());
const SCRIPT_PATH = path.join(REPO_ROOT, 'scripts', 'Invoke-KoreNetVerificationSuite.ps1');
const RECEIPT_DIR = path.join(REPO_ROOT, 'receipts');
const PWSH = process.env['VERIFY_PWSH'] ?? 'pwsh';
const RUN_TIMEOUT_MS = parseInt(process.env['VERIFY_TIMEOUT_MS'] ?? '180000', 10);

// Static registry (mirrors the priority-ordered $Tools in the PS script). Used for
// verify.listTools and to validate/allow-list -Only keys (no arbitrary arg injection).
const TOOL_REGISTRY: ReadonlyArray<{ key: string; tool: string; domain: string; priority: number }> = [
  { key: 'deployment-verification', tool: 'Deployment Verification', domain: 'Deployment', priority: 1 },
  { key: 'deployment-history', tool: 'Deployment History', domain: 'Deployment', priority: 1 },
  { key: 'release-history', tool: 'Release History', domain: 'Deployment', priority: 1 },
  { key: 'deployment-receipts', tool: 'Deployment Receipts', domain: 'Deployment', priority: 1 },
  { key: 'environment-status', tool: 'Environment Status', domain: 'Deployment', priority: 1 },
  { key: 'version-verification', tool: 'Version Verification', domain: 'Deployment', priority: 1 },
  { key: 'rollback-status', tool: 'Rollback Status', domain: 'Deployment', priority: 1 },
  { key: 'publication-verification', tool: 'Publication Verification', domain: 'Publication', priority: 1 },
  { key: 'domain-publication-status', tool: 'Domain Publication Status', domain: 'Publication', priority: 1 },
  { key: 'site-registry-lookup', tool: 'Site Registry Lookup', domain: 'Publication', priority: 1 },
  { key: 'publication-receipts', tool: 'Publication Receipts', domain: 'Publication', priority: 1 },
  { key: 'website-health-monitoring', tool: 'Website Health Monitoring', domain: 'Publication', priority: 1 },
  { key: 'route-validation', tool: 'Route Validation', domain: 'Publication', priority: 1 },
  { key: 'navigation-validation', tool: 'Navigation Validation', domain: 'Publication', priority: 1 },
  { key: 'functional-validation', tool: 'Functional Validation', domain: 'Publication', priority: 1 },
  { key: 'https-ssl-validation', tool: 'HTTPS / SSL Validation', domain: 'Publication', priority: 1 },
  { key: 'dns-validation', tool: 'DNS Validation', domain: 'Publication', priority: 1 },
  { key: 'dns-ssl-verification', tool: 'DNS / SSL Verification', domain: 'Publication', priority: 1 },
  { key: 'site-health', tool: 'Site Health', domain: 'Publication', priority: 1 },
  { key: 'api-health', tool: 'API Health', domain: 'Publication', priority: 1 },
  { key: 'service-availability-monitoring', tool: 'Service Availability Monitoring', domain: 'Publication', priority: 1 },
  { key: 'kcm1-health', tool: 'KCM1 Health', domain: 'KCM1', priority: 1 },
  { key: 'payroll-readiness', tool: 'Payroll Readiness', domain: 'Payroll', priority: 1 },
  { key: 'employee-record-checker', tool: 'Employee Record Checker', domain: 'Payroll', priority: 1 },
  { key: 'benefits-link-checker', tool: 'Benefits Link Checker', domain: 'Payroll', priority: 1 },
  { key: 'search-bar-visibility', tool: 'Search Bar Visibility', domain: 'Search', priority: 2 },
  { key: 'global-search-verify', tool: 'Global Search Verification', domain: 'Search', priority: 2 },
  { key: 'search-catalog-export', tool: 'Search Catalog Export', domain: 'Search', priority: 2 },
  { key: 'search-index-health', tool: 'Search Index Health', domain: 'Search', priority: 2 },
  { key: 'search-result-validator', tool: 'Search Result Validator', domain: 'Search', priority: 2 },
  { key: 'discovery-catalog-membership', tool: 'Discovery Catalog Membership Verification', domain: 'Search', priority: 2 },
  { key: 'search-visibility-verification', tool: 'Search Visibility Verification', domain: 'Search', priority: 2 },
  { key: 'query-audit-logger', tool: 'Query Audit Logger', domain: 'Search', priority: 2 },
  { key: 'correlation-id-tracker', tool: 'Correlation ID Tracker', domain: 'Search', priority: 2 },
  { key: 'search-validation-receipts', tool: 'Search Validation Receipts', domain: 'Search', priority: 2 },
  { key: 'audit-logs', tool: 'Audit Logs', domain: 'Observability', priority: 3 },
  { key: 'application-logs', tool: 'Application Logs', domain: 'Observability', priority: 3 },
  { key: 'event-logs', tool: 'Event Logs', domain: 'Observability', priority: 3 },
  { key: 'error-logs', tool: 'Error Logs', domain: 'Observability', priority: 3 },
  { key: 'service-health-dashboards', tool: 'Service Health Dashboards', domain: 'Observability', priority: 3 },
  { key: 'banking-site-validator', tool: 'Banking Site Validator', domain: 'Banking', priority: 3 },
  { key: 'banking-function-validation', tool: 'Banking Function Validation', domain: 'Banking', priority: 3 },
  { key: 'personal-banking', tool: 'Personal Banking', domain: 'Banking', priority: 3 },
  { key: 'payroll-dashboard', tool: 'Payroll Dashboard', domain: 'Banking', priority: 3 },
  { key: 'ongoing-payments', tool: 'Ongoing Payments', domain: 'Banking', priority: 3 },
  { key: 'benefits-validation', tool: 'Benefits', domain: 'Banking', priority: 3 },
  { key: 'insurance-validation', tool: 'Insurance', domain: 'Banking', priority: 3 },
  { key: 'statements-validation', tool: 'Statements', domain: 'Banking', priority: 3 },
  { key: 'support-centre-validation', tool: 'Support Centre', domain: 'Banking', priority: 3 },
  { key: 'payment-function-validation', tool: 'Payment Function Validation', domain: 'Payments', priority: 3 },
  { key: 'domestic-wire-transfers', tool: 'Domestic Wire Transfers', domain: 'Payments', priority: 3 },
  { key: 'international-wire-transfers', tool: 'International Wire Transfers', domain: 'Payments', priority: 3 },
  { key: 'swift-transfers', tool: 'SWIFT Transfers', domain: 'Payments', priority: 3 },
  { key: 'uetr-tracking', tool: 'UETR Tracking', domain: 'Payments', priority: 3 },
  { key: 'interac-e-transfer', tool: 'Interac e-Transfer', domain: 'Payments', priority: 3 },
  { key: 'ach-validation', tool: 'ACH', domain: 'Payments', priority: 3 },
  { key: 'rtp-validation', tool: 'RTP', domain: 'Payments', priority: 3 },
  { key: 'fednow-validation', tool: 'FedNow', domain: 'Payments', priority: 3 },
  { key: 'digital-wallet-validation', tool: 'Digital Wallet Validation', domain: 'Wallets', priority: 3 },
  { key: 'apple-pay-validation', tool: 'Apple Pay', domain: 'Wallets', priority: 3 },
  { key: 'google-pay-validation', tool: 'Google Pay', domain: 'Wallets', priority: 3 },
  { key: 'amazon-pay-validation', tool: 'Amazon Pay', domain: 'Wallets', priority: 3 },
  { key: 'wallet-device-management', tool: 'Wallet Device Management', domain: 'Wallets', priority: 3 },
  { key: 'token-management', tool: 'Token Management', domain: 'Wallets', priority: 3 },
  { key: 'fabric-workspace-health', tool: 'Fabric Workspace Health', domain: 'Fabric', priority: 4 },
  { key: 'pipeline-health', tool: 'Pipeline Health', domain: 'Fabric', priority: 4 },
  { key: 'dashboard-validator', tool: 'Dashboard Validator', domain: 'Fabric', priority: 4 },
  { key: 'fabric-integration', tool: 'Frontend/Backend Fabric Integration', domain: 'Fabric', priority: 4 },
  { key: 'treasury-file-count', tool: 'Treasury File Count', domain: 'Treasury', priority: 5 },
  { key: 'treasury-migration', tool: 'Treasury Migration Tracker', domain: 'Treasury', priority: 5 },
  { key: 'treasury-status', tool: 'Treasury Status Tool', domain: 'Treasury', priority: 5 },
  { key: 'settlement-validation', tool: 'Settlement Validation', domain: 'Settlement', priority: 5 },
  { key: 'escrow-validation', tool: 'Escrow Validation', domain: 'Escrow', priority: 5 },
  { key: 'platform-replacement-validation', tool: 'Platform Replacement Validation', domain: 'Replacement', priority: 6 },
  { key: 'feature-parity-validation', tool: 'Feature Parity Validation', domain: 'Replacement', priority: 6 },
  { key: 'functional-replacement-validation', tool: 'Functional Replacement Validation', domain: 'Replacement', priority: 6 },
  { key: 'redirect-validation', tool: 'Redirect Validation', domain: 'Replacement', priority: 6 },
  { key: 'content-validation', tool: 'Content Validation', domain: 'Replacement', priority: 6 },
  { key: 'layout-validation', tool: 'Layout Validation', domain: 'Replacement', priority: 6 },
  { key: 'migration-replacement-reporting', tool: 'Migration / Replacement Reporting', domain: 'Replacement', priority: 6 },
  { key: 'validation-reports', tool: 'Validation Reports', domain: 'Evidence', priority: 6 },
  { key: 'audit-records', tool: 'Audit Records', domain: 'Evidence', priority: 6 },
  { key: 'change-management', tool: 'Change Management', domain: 'ChangeControl', priority: 6 },
  { key: 'release-records', tool: 'Release Records', domain: 'ChangeControl', priority: 6 },
  { key: 'change-records', tool: 'Change Records', domain: 'ChangeControl', priority: 6 },
  { key: 'approval-records', tool: 'Approval Records', domain: 'ChangeControl', priority: 6 },
  { key: 'production-deployment-records', tool: 'Production Deployment Records', domain: 'ChangeControl', priority: 6 },
  { key: 'ncd-instrument-validator', tool: 'NCD Instrument Validator', domain: 'NCD', priority: 6 },
  { key: 'chain-continuity', tool: 'Chain Continuity Tool', domain: 'NCD', priority: 6 },
  { key: 'role-verification', tool: 'Role Verification', domain: 'Compliance', priority: 7 },
  { key: 'kyc-aml-status', tool: 'KYC/AML Status', domain: 'Compliance', priority: 7 },
  { key: 'privacy-checker', tool: 'Privacy Checker', domain: 'Compliance', priority: 7 },
  { key: 'agent-status-monitor', tool: 'Agent Status Monitor', domain: 'Agents', priority: 8 },
  { key: 'agent-evidence-collector', tool: 'Agent Evidence Collector', domain: 'Agents', priority: 8 },
  { key: 'agent-verification-reporter', tool: 'Agent Verification Reporter', domain: 'Agents', priority: 8 },
];
const VALID_KEYS = new Set(TOOL_REGISTRY.map((t) => t.key));
const RECEIPT_ID_RE = /^RCPT-KRN-\d{4}-VS\d{6,}$/;
const REPORT_KEYS = {
  deployment: ['deployment-verification', 'deployment-history', 'release-history', 'deployment-receipts', 'environment-status', 'version-verification', 'rollback-status'],
  publication: ['publication-verification', 'domain-publication-status', 'site-registry-lookup', 'publication-receipts', 'website-health-monitoring', 'route-validation', 'navigation-validation', 'functional-validation', 'https-ssl-validation', 'dns-validation', 'dns-ssl-verification', 'site-health', 'api-health', 'service-availability-monitoring'],
  searchCatalog: ['search-catalog-export', 'discovery-catalog-membership', 'search-visibility-verification'],
  searchIndex: ['search-index-health'],
  searchResult: ['search-result-validator', 'query-audit-logger', 'correlation-id-tracker', 'search-validation-receipts'],
  treasury: ['treasury-status'],
  settlement: ['settlement-validation'],
  escrow: ['escrow-validation'],
} as const;

const serviceBusClient = SERVICE_BUS_NAMESPACE_FQDN
  ? new ServiceBusClient(SERVICE_BUS_NAMESPACE_FQDN, new DefaultAzureCredential())
  : undefined;

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  // Diagnostics MUST go to stderr: in stdio transport mode stdout is the MCP
  // JSON-RPC channel, so writing logs there corrupts the protocol stream.
  process.stderr.write(JSON.stringify({ timestamp: new Date().toISOString(), source: SERVICE_NAME, correlationId, severity, message, ...(data !== undefined ? { data } : {}) }) + '\n');
}

async function routeError(correlationId: string, errorCode: string, message: string, context?: unknown): Promise<void> {
  log(correlationId, 'HIGH', message, { errorCode, topic: ERROR_TOPIC, context });
  if (!serviceBusClient) return;
  const sender = serviceBusClient.createSender(ERROR_TOPIC);
  try {
    await sender.sendMessages({
      body: { correlationId, severity: 'HIGH', source: SERVICE_NAME, timestamp: new Date().toISOString(), error: { code: errorCode, message, category: 'infrastructure' }, context },
      contentType: 'application/json',
      correlationId,
      applicationProperties: { severity: 'HIGH', source: SERVICE_NAME, errorCode },
    });
  } catch (err: unknown) {
    log(correlationId, 'HIGH', 'Error routing publish failed', { errorCode, message: err instanceof Error ? err.message : String(err) });
  } finally {
    await sender.close();
  }
}

async function tool<T>(name: string, correlationId: string, op: () => Promise<T>, context?: Record<string, unknown>) {
  try {
    const data = await op();
    log(correlationId, 'LOW', name, context);
    return { content: [{ type: 'text' as const, text: JSON.stringify(data) }] };
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : String(err);
    await routeError(correlationId, `${name.replace(/\./g, '_').toUpperCase()}_FAILED`, `${name} failed: ${message}`, context);
    return createToolFailureResult(name, correlationId, { context }, err);
  }
}

// --- Suite runner (reuse the PS script; parse the emitted receipt) --------------

function runPwsh(args: string[]): Promise<{ stdout: string; stderr: string; code: number }> {
  return new Promise((resolve) => {
    execFile(PWSH, args, { cwd: REPO_ROOT, timeout: RUN_TIMEOUT_MS, maxBuffer: 16 * 1024 * 1024, windowsHide: true }, (err, stdout, stderr) => {
      const code = (err && typeof (err as { code?: unknown }).code === 'number') ? (err as { code: number }).code : (err ? 1 : 0);
      resolve({ stdout: stdout ?? '', stderr: stderr ?? '', code });
    });
  });
}

async function runSuite(correlationId: string, only?: string[], query?: string, skipCluster?: boolean): Promise<unknown> {
  // validate keys against the allow-list (no arbitrary -Only injection)
  if (only && only.length) {
    const bad = only.filter((k) => !VALID_KEYS.has(k));
    if (bad.length) throw new Error(`unknown tool key(s): ${bad.join(', ')}. Use verify.listTools.`);
  }
  const args = ['-NoProfile', '-File', SCRIPT_PATH, '-CorrelationId', correlationId, '-ReceiptDir', RECEIPT_DIR];
  if (only && only.length) { args.push('-Only', only.join(',')); }
  if (query) { args.push('-Query', query); }
  if (skipCluster) { args.push('-SkipCluster'); }

  const { stdout, stderr, code } = await runPwsh(args);

  // The script prints the receipt id; read that receipt (the authoritative evidence).
  const idMatch = stdout.match(/RCPT-KRN-\d{4}-VS\d{6,}/);
  if (idMatch) {
    const rid = idMatch[0];
    const raw = await fs.readFile(path.join(RECEIPT_DIR, `${rid}.json`), 'utf-8');
    return z.object({
      receiptId: z.literal(rid),
      correlationId: z.literal(correlationId),
      readOnly: z.literal(true),
      results: z.array(z.object({ correlationId: z.literal(correlationId) }).passthrough()),
    }).passthrough().parse(JSON.parse(raw));
  }
  if (code !== 0 && !idMatch) {
    throw new Error(`verification suite failed (exit ${code}): ${(stderr || stdout).slice(-500)}`);
  }
  throw new Error('verification suite returned no authoritative receipt');
}

function assertAllowedEvidenceUrl(raw: string): URL {
  const url = new URL(raw);
  const host = url.hostname.toLowerCase();
  const allowedHost = host === 'korenet.cloud' || host.endsWith('.korenet.cloud') || host === 'localhost' || host === '127.0.0.1';
  if (!allowedHost || !['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
    throw new Error('evidence URLs must use http(s), contain no credentials, and target korenet.cloud or local validation hosts');
  }
  return url;
}

function structuralHtmlEvidence(body: string): Record<string, number> {
  const count = (pattern: RegExp): number => body.match(pattern)?.length ?? 0;
  return {
    headers: count(/<header\b/gi),
    navs: count(/<nav\b/gi),
    mains: count(/<main\b/gi),
    sections: count(/<section\b/gi),
    forms: count(/<form\b/gi),
    links: count(/<a\b/gi),
    buttons: count(/<button\b/gi),
    footers: count(/<footer\b/gi),
  };
}

async function fetchPageEvidence(base: URL, route: string, correlationId: string): Promise<Record<string, unknown>> {
  const routePath = route.startsWith('/') ? route : `/${route}`;
  const url = new URL(routePath, base);
  if (url.origin !== base.origin || url.username || url.password) {
    throw new Error('evidence routes must remain on the approved origin');
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12_000);
  try {
    const response = await fetch(url, { method: 'GET', redirect: 'manual', signal: controller.signal, headers: { 'user-agent': SERVICE_NAME, 'x-correlation-id': correlationId } });
    const body = (await response.text()).slice(0, 2_000_000);
    return {
      url: url.toString(),
      status: response.status,
      location: response.headers.get('location'),
      contentType: response.headers.get('content-type'),
      bytesInspected: Buffer.byteLength(body),
      sha256: createHash('sha256').update(body).digest('hex'),
      title: body.match(/<title[^>]*>([\s\S]*?)<\/title>/i)?.[1]?.replace(/\s+/g, ' ').trim() ?? null,
      structure: structuralHtmlEvidence(body),
      body,
    };
  } finally {
    clearTimeout(timeout);
  }
}

function withoutBody(evidence: Record<string, unknown>): Record<string, unknown> {
  const safe = { ...evidence };
  delete safe.body;
  return safe;
}

async function writeVerificationReceipt(kind: string, correlationId: string, payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  await fs.mkdir(RECEIPT_DIR, { recursive: true });
  const now = new Date();
  const digits = now.toISOString().replace(/\D/g, '').slice(0, 14) + String(Math.floor(Math.random() * 10_000)).padStart(4, '0');
  const receiptId = `RCPT-KRN-${now.getUTCFullYear()}-VS${digits}`;
  const receipt = { receiptId, kind, correlationId, generatedAtUtc: now.toISOString(), readOnly: true, ...payload };
  await fs.writeFile(path.join(RECEIPT_DIR, `${receiptId}.json`), JSON.stringify(receipt, null, 2) + '\n', 'utf8');
  return receipt;
}

async function runNamedReport(report: string, keys: readonly string[], correlationId: string, query?: string, skipCluster?: boolean): Promise<Record<string, unknown>> {
  const receipt = await runSuite(correlationId, [...keys], query, skipCluster);
  return { report, correlationId, requestedChecks: keys, receipt };
}

// --- MCP server ----------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });
  {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const _rawTool = (mcpServer.tool as any).bind(mcpServer);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer as any).tool = (toolName: string, ...rest: unknown[]) => {
      const compliant = toolName.replace(/\./g, '_');
      const registration = _rawTool(compliant, ...rest);
      if (compliant !== toolName) { try { _rawTool(toolName, ...rest); } catch { /* alias best-effort */ } }
      return registration;
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'verify.listTools',
    'List the available verification tools (key / tool / domain / priority). Read-only, static registry.',
    { correlationId: z.string().uuid().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('verify.listTools', corrId, async () => ({ correlationId: corrId, count: TOOL_REGISTRY.length, tools: TOOL_REGISTRY }));
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'verify.run',
    'Run the KoreNet Verification Suite (read-only) and return the RCPT receipt (evidence + statuses). Optionally scope with `only` tool keys, drive the search flow with `query`, or skip cluster discovery.',
    {
      only: z.array(z.string()).max(100).optional(),
      query: z.string().max(200).optional(),
      skipCluster: z.boolean().optional(),
      correlationId: z.string().uuid().optional(),
    },
    async (a: { only?: string[]; query?: string; skipCluster?: boolean; correlationId?: string }) => {
      const corrId = a.correlationId ?? uuidv4();
      return tool('verify.run', corrId, async () => {
        const receipt = await runSuite(corrId, a.only, a.query, a.skipCluster);
        return { correlationId: corrId, receipt };
      }, { only: a.only, query: a.query, skipCluster: a.skipCluster });
    }
  );

  const reportTools: ReadonlyArray<{ name: string; description: string; report: string; keys: readonly string[] }> = [
    { name: 'verify.deploymentVerificationReport', description: 'Generate an evidence-backed deployment report covering readiness, history, releases, receipts, environment, versions, and rollback status.', report: 'Deployment Verification Report', keys: REPORT_KEYS.deployment },
    { name: 'verify.publicationVerificationReport', description: 'Generate an evidence-backed publication report covering domains, registry, receipts, routes, DNS, TLS, site/API health, and availability.', report: 'Publication Verification Report', keys: REPORT_KEYS.publication },
    { name: 'verify.searchCatalogExport', description: 'Export the discovered Search catalog and verify discovery membership and visibility.', report: 'Search Catalog Export', keys: REPORT_KEYS.searchCatalog },
    { name: 'verify.searchIndexHealthReport', description: 'Generate a Search index health report from the registered read-only probe.', report: 'Search Index Health Report', keys: REPORT_KEYS.searchIndex },
    { name: 'verify.treasuryStatus', description: 'Read and receipt the treasury status verification surface. No money movement.', report: 'Treasury Status Report', keys: REPORT_KEYS.treasury },
    { name: 'verify.settlementValidation', description: 'Validate and receipt the settlement read-plane health. No settlement execution.', report: 'Settlement Validation Report', keys: REPORT_KEYS.settlement },
    { name: 'verify.escrowValidation', description: 'Validate and receipt the escrow read-plane health. No contract mutation.', report: 'Escrow Validation Report', keys: REPORT_KEYS.escrow },
  ];
  for (const definition of reportTools) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (mcpServer.tool as any)(
      definition.name,
      definition.description,
      { skipCluster: z.boolean().optional(), correlationId: z.string().uuid().optional() },
      async ({ skipCluster, correlationId }: { skipCluster?: boolean; correlationId?: string }) => {
        const corrId = correlationId ?? uuidv4();
        return tool(definition.name, corrId, () => runNamedReport(definition.report, definition.keys, corrId, undefined, skipCluster), { checks: definition.keys });
      },
    );
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'verify.searchResultValidatorReport',
    'Run a Search query through the live result validator and return correlated audit/receipt evidence.',
    { query: z.string().min(1).max(200), skipCluster: z.boolean().optional(), correlationId: z.string().uuid().optional() },
    async ({ query, skipCluster, correlationId }: { query: string; skipCluster?: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('verify.searchResultValidatorReport', corrId, () => runNamedReport('Search Result Validator Report', REPORT_KEYS.searchResult, corrId, query, skipCluster), { query });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'verify.platformReplacementValidationReport',
    'Compare an explicit KoreNet/local source and replacement target for route availability, redirects, expected content, feature parity, and structural layout. Read-only; does not claim pixel parity.',
    {
      sourceUrl: z.string().url(),
      targetUrl: z.string().url(),
      expectedPaths: z.array(z.string().max(300)).min(1).max(50),
      expectedText: z.array(z.string().min(1).max(300)).max(50).optional(),
      correlationId: z.string().uuid().optional(),
    },
    async ({ sourceUrl, targetUrl, expectedPaths, expectedText, correlationId }: { sourceUrl: string; targetUrl: string; expectedPaths: string[]; expectedText?: string[]; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('verify.platformReplacementValidationReport', corrId, async () => {
        const source = assertAllowedEvidenceUrl(sourceUrl);
        const target = assertAllowedEvidenceUrl(targetUrl);
        const rows: Record<string, unknown>[] = [];
        for (const route of expectedPaths) {
          const sourceEvidence = await fetchPageEvidence(source, route, corrId);
          const targetEvidence = await fetchPageEvidence(target, route, corrId);
          const sourceBody = String(sourceEvidence.body ?? '');
          const targetBody = String(targetEvidence.body ?? '');
          const markers = expectedText ?? [];
          const missingMarkers = markers.filter((marker) => !targetBody.includes(marker));
          const sourceStatus = Number(sourceEvidence.status);
          const targetStatus = Number(targetEvidence.status);
          const sourceClass = Math.floor(sourceStatus / 100);
          const targetClass = Math.floor(targetStatus / 100);
          const sourceStructure = JSON.stringify(sourceEvidence.structure);
          const targetStructure = JSON.stringify(targetEvidence.structure);
          rows.push({
            route,
            source: withoutBody(sourceEvidence),
            target: withoutBody(targetEvidence),
            checks: {
              routeAvailable: targetStatus >= 200 && targetStatus < 400,
              statusClassParity: sourceClass === targetClass,
              contentMarkersPresent: missingMarkers.length === 0,
              missingMarkers,
              structuralLayoutParity: sourceStructure === targetStructure,
              exactContentParity: sourceBody === targetBody,
              redirectTarget: targetEvidence.location,
            },
          });
        }
        const failed = rows.filter((row) => {
          const checks = row.checks as Record<string, unknown>;
          return checks.routeAvailable !== true || checks.statusClassParity !== true || checks.contentMarkersPresent !== true;
        });
        const receipt = await writeVerificationReceipt('platform-replacement-validation', corrId, {
          status: failed.length === 0 ? 'PASS' : 'FAIL',
          sourceUrl: source.toString(),
          targetUrl: target.toString(),
          routesChecked: rows.length,
          failedRoutes: failed.length,
          featureParityBasis: 'expected routes, HTTP status classes, and caller-supplied content markers',
          layoutValidation: 'HTML structural counts only',
          pixelParityVerified: false,
          results: rows,
        });
        return { report: 'Platform Replacement Validation Report', correlationId: corrId, receipt };
      }, { sourceUrl, targetUrl, expectedPaths });
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'verify.getReceipt',
    'Read a previously-emitted verification receipt by id (RCPT-KRN-YYYY-VS...). Read-only.',
    { receiptId: z.string().min(1), correlationId: z.string().uuid().optional() },
    async ({ receiptId, correlationId }: { receiptId: string; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      return tool('verify.getReceipt', corrId, async () => {
        if (!RECEIPT_ID_RE.test(receiptId)) throw new Error(`invalid receiptId: ${receiptId}`);
        const raw = await fs.readFile(path.join(RECEIPT_DIR, `${receiptId}.json`), 'utf-8');
        return { correlationId: corrId, receipt: JSON.parse(raw) };
      }, { receiptId });
    }
  );

  return mcpServer;
}

// --- Transport + health --------------------------------------------------------

const app = express();
app.get(['/health', '/healthz'], (_req, res) => res.status(200).json({ status: 'healthy', service: SERVICE_NAME, repoRoot: REPO_ROOT, scriptPath: SCRIPT_PATH, timestamp: new Date().toISOString() }));
app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  try {
    await fs.access(SCRIPT_PATH);
    return res.status(200).json({ status: 'ready', service: SERVICE_NAME, correlationId });
  } catch (err: unknown) {
    return res.status(503).json({ status: 'not ready', reason: `verification script not found at ${SCRIPT_PATH}: ${err instanceof Error ? err.message : String(err)}`, correlationId });
  }
});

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
    if (!session) { res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session not found' }, id: null }); return; }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport: StreamableHTTPServerTransport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (id: string): void => { sessions.set(id, { server, transport }); },
      onsessionclosed: (id: string): void => { sessions.delete(id); },
    });
    transport.onclose = () => { if (transport.sessionId) sessions.delete(transport.sessionId); };
    session = { server, transport };
    try { await server.connect(transport); } catch { sessions.delete(transport.sessionId ?? ''); await transport.close().catch(() => undefined); res.status(500).json({ jsonrpc: '2.0', error: { code: -32603, message: 'Internal error: transport connect failed' }, id: null }); return; }
  } else {
    res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' }, id: null });
    return;
  }
  await session.transport.handleRequest(req, res, req.body);
}

async function main(): Promise<void> {
  const httpEnabled = process.env['MCP_HTTP_ENABLED'] === 'true';
  if (httpEnabled) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => { try { await handleMcpHttpRequest(sessions, req, res); } catch (err: unknown) { next(err); } });
    // Only bind the HTTP/health port in HTTP mode. In stdio mode (how the hub
    // spawns this server) binding a fixed port crashes on EADDRINUSE and the
    // MCP handshake never completes -> zero tools exposed.
    app.listen(PORT, () => log('startup', 'LOW', `Health server listening on :${PORT} (MCP HTTP at /mcp)`, { repoRoot: REPO_ROOT, scriptPath: SCRIPT_PATH }));
  } else {
    const server = createMcpServer();
    await server.connect(new StdioServerTransport());
  }
  log('startup', 'LOW', `${SERVICE_NAME} started`);
}

main().catch((err: unknown) => { log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`); process.exit(1); });
