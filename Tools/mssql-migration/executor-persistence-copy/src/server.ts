import { randomUUID } from 'node:crypto';
import { readFile, realpath, stat } from 'node:fs/promises';
import path from 'node:path';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { CallToolRequestSchema, ListToolsRequestSchema } from '@modelcontextprotocol/sdk/types.js';
import { z } from 'zod';
import { loadApprovalNonceStoreFromEnv } from '../../../runbook-executor/src/approvalNonceStore';
import { loadApprovalReceiptSignerFromEnv } from '../../../runbook-executor/src/approvalAcceptanceReceipt';
import { loadTrustedAuthoritiesFromEnv } from '../../../runbook-executor/src/approvalEnvelope';
import { loadPreflightConfigFromEnv } from '../../../runbook-executor/src/pnrPreflight';
import { COPY_IDENTITY, type CopyOutcome } from './executorPersistenceCopy';
import { createExecutorCopyDispatcher, EXECUTOR_COPY_RUNBOOK_ID } from './executorCopyDispatcher';
import { sourceAuthentication } from './sourceAuthentication';

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error('MIGRATION_HOST_CONFIGURATION_REQUIRED');
  return value;
}

async function createRuntimeDispatcher() {
  const tenantId = z.string().uuid().parse(required('EXECUTOR_TENANT_ID'));
  const namespace = required('SERVICEBUS_FULLY_QUALIFIED_NAMESPACE');
  if (!/^[a-z0-9-]+\.servicebus\.windows\.net$/.test(namespace)) throw new Error('INVALID_SERVICEBUS_NAMESPACE');
  const teamId = z.string().uuid().parse(required('TEAMS_TEAM_ID'));
  const channelId = required('TEAMS_CHANNEL_ID');
  const root = await realpath(required('EXECUTOR_COPY_REVIEW_ROOT'));
  const nonceTableEndpoint = required('KORENET_APPROVAL_NONCE_TABLE_ENDPOINT');
  const nonceTableName = required('KORENET_APPROVAL_NONCE_TABLE_NAME');
  const credential = new DefaultAzureCredential();
  const bus = new ServiceBusClient(namespace, credential);
  const emit = async (event: Record<string, unknown>, failure: boolean): Promise<void> => {
    const message = { ...event, source: 'executor-history-copy-dispatcher', severity: failure ? 'HIGH' : 'INFO' };
    process.stderr.write(`${JSON.stringify(message)}\n`);
    const sender = bus.createSender(failure ? 'korenet-infrastructure-errors' : 'korenet-infrastructure-events');
    try { await sender.sendMessages({ body: message, contentType: 'application/json',
      correlationId: String(event.correlationId), subject: String(event.eventType) }); }
    finally { await sender.close(); }
    if (failure) {
      const token = await credential.getToken('https://graph.microsoft.com/.default');
      const response = await fetch(`https://graph.microsoft.com/v1.0/teams/${teamId}/channels/${encodeURIComponent(channelId)}/messages`, {
        method: 'POST', signal: AbortSignal.timeout(10000), headers: {
          Authorization: `Bearer ${token.token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ body: { contentType: 'text', content: JSON.stringify(message) } }),
      });
      if (!response.ok) throw new Error('MIGRATION_TEAMS_ALERT_FAILED');
    }
  };
  const dispatcher = createExecutorCopyDispatcher({ tenantId,
    enabled: process.env.EXECUTOR_COPY_ENABLED === 'true',
    preflight: loadPreflightConfigFromEnv(), nonceTableEndpoint, nonceTableName,
    nonceStore: loadApprovalNonceStoreFromEnv(nonceTableEndpoint, nonceTableName),
    receiptSigner: loadApprovalReceiptSignerFromEnv(),
    loadAuthorities: async () => loadTrustedAuthoritiesFromEnv(),
    loadReviewedArtifact: async reference => {
      if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.json$/.test(reference)) throw new Error('INVALID_REVIEW_REFERENCE');
      const target = await realpath(path.join(root, reference));
      if (path.dirname(target) !== root) throw new Error('REVIEW_OUTSIDE_APPROVED_ROOT');
      const metadata = await stat(target);
      if (!metadata.isFile() || metadata.size > 65536) throw new Error('INVALID_REVIEW_ARTIFACT');
      return readFile(target);
    },
    config: {
      source: { host: COPY_IDENTITY.sourceHost, database: COPY_IDENTITY.sourceDatabase,
        ...sourceAuthentication(process.env, async () => (await credential.getToken('https://ossrdbms-aad.database.windows.net/.default')).token),
        port: 5432, ssl: { rejectUnauthorized: true } },
      target: { server: COPY_IDENTITY.targetHost, database: COPY_IDENTITY.targetDatabase, port: 1433,
        authentication: { type: 'azure-active-directory-default', options: {} },
        options: { encrypt: true, trustServerCertificate: false } },
      emit: async (outcome: CopyOutcome) => emit(outcome,
        outcome.status === 'UNKNOWN' || (outcome.status === 'BLOCKED' && outcome.code !== 'PARITY_REPROVED')),
    },
    reportAuthorization: event => emit(event, false),
    reportFailure: event => emit(event, true),
  });
  return { dispatcher, bus, emit, tenantId };
}

async function main(): Promise<void> {
  let runtime: Awaited<ReturnType<typeof createRuntimeDispatcher>> | undefined;
  const server = new Server({ name: 'executor-history-copy-dispatcher', version: '1.0.0' }, { capabilities: { tools: {} } });
  server.setRequestHandler(ListToolsRequestSchema, async () => ({ tools: [
    { name: 'runbooks_listRegistered', description: 'Read isolated registration, not readiness.',
      inputSchema: { type: 'object' as const, properties: {}, additionalProperties: false } },
    { name: 'runbooks_execute', description: 'Plan by default; live copy requires signed approval, exact confirmation, PNR and reviewed freeze.',
      inputSchema: { type: 'object' as const, required: ['runbookId', 'request'], additionalProperties: false,
        properties: { runbookId: { const: EXECUTOR_COPY_RUNBOOK_ID }, execute: { type: 'boolean', default: false },
          request: { type: 'object' }, review: { type: 'object' }, confirmationPhrase: { type: 'string' },
          approvalEnvelope: { type: 'object' } } } },
  ] }));
  server.setRequestHandler(CallToolRequestSchema, async call => {
      if (call.params.name === 'runbooks_listRegistered')
        return { content: [{ type: 'text' as const, text: JSON.stringify({ runbooks: [{
          runbookId: EXECUTOR_COPY_RUNBOOK_ID, registered: true,
          executable: false, disabledForExecution: process.env.EXECUTOR_COPY_ENABLED !== 'true',
          executionPath: 'isolated-migration-dispatcher', defaultExecute: false,
          readiness: 'NOT_EVALUATED', requiresConfiguredRuntimeAndReviewedRequest: true,
        }] }) }] };
      if (call.params.name !== 'runbooks_execute') throw new Error('TOOL_NOT_REGISTERED');
      const input = call.params.arguments ?? {};
      try {
        runtime ??= await createRuntimeDispatcher();
        const outcome = await runtime.dispatcher.runbooks_execute(input);
        return { isError: outcome.status === 'BLOCKED' || outcome.status === 'UNKNOWN',
          content: [{ type: 'text', text: JSON.stringify(outcome) }] };
      } catch {
        const request = z.record(z.unknown()).safeParse(input.request);
        const correlationId = z.string().uuid().safeParse(request.success ? request.data.correlationId : undefined);
        const event = { tenantId: runtime?.tenantId, correlationId: correlationId.success ? correlationId.data : randomUUID(),
          causationId: correlationId.success ? correlationId.data : randomUUID(), timestampUtc: new Date().toISOString(),
          eventType: 'EXECUTOR_HISTORY_COPY_DISPATCH_FAILED', code: 'REJECTED_RECONCILE_BEFORE_RETRY' };
        if (runtime) await runtime.emit(event, true);
        else process.stderr.write(`${JSON.stringify({ ...event, severity: 'HIGH',
          remoteAuditDelivery: 'UNAVAILABLE_UNCONFIGURED_RUNTIME' })}\n`);
        return { isError: true, content: [{ type: 'text', text: JSON.stringify({ status: 'BLOCKED_OR_UNKNOWN', retryAllowed: false }) }] };
      }
    });
  const shutdown = async () => { await server.close(); if (runtime) await runtime.bus.close(); };
  process.once('SIGINT', () => { void shutdown().catch(() => { process.exitCode = 1; }); });
  process.once('SIGTERM', () => { void shutdown().catch(() => { process.exitCode = 1; }); });
  await server.connect(new StdioServerTransport());
}

void main().catch(() => {
  process.stderr.write(`${JSON.stringify({ eventType: 'MIGRATION_HOST_STARTUP_FAILED', severity: 'HIGH',
    source: 'executor-history-copy-dispatcher', timestampUtc: new Date().toISOString(),
    correlationId: randomUUID(), code: 'CONFIGURATION_OR_RUNTIME_UNAVAILABLE' })}\n`);
  process.exitCode = 1;
});