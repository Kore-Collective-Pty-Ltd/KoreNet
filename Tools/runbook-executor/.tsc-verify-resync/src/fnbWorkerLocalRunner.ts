import { open } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { z } from 'zod';
import { approvalEnvelopeSchema } from './runbookExecuteSchema';
import { loadTrustedAuthoritiesFromEnv } from './approvalEnvelope';
import { loadApprovalNonceStoreFromEnv } from './approvalNonceStore';
import { loadApprovalReceiptSignerFromEnv } from './approvalAcceptanceReceipt';
import { loadPreflightConfigFromEnv } from './pnrPreflight';
import { postTeamsAlert } from './teamsAlert';
import { dispatchLocalFnbWorkerRollout, FNB_WORKER_ROLLOUT_ID,
  type FnbWorkerRolloutReport } from './fnbWorkerRolloutRunbook';

const packetPath = '/var/run/fnb-worker-approval/request.json';
const maximumPacketBytes = 65536;
const topic = 'korenet-infrastructure-errors';
export function loadFnbWorkerPreflight(env: NodeJS.ProcessEnv) {
  const config = loadPreflightConfigFromEnv(env);
  const origin = 'https://pnr.korenet.cloud';
  if (config.pnrPreflightUrl !== origin || config.pnrPreflightDisabled
    || config.statusPath !== '/api/v1/pnr/go-live/status') throw new Error('Invalid public PNR binding');
  const ingressBearer = z.string().min(1).regex(/^[^\s\r\n]+$/).parse(env.PNR_INGRESS_BEARER);
  const operationsKey = z.string().min(1).regex(/^[^\s\r\n]+$/).parse(config.pnrPreflightToken);
  const fetchImpl: typeof fetch = async (input, init) => {
    if (input !== `${origin}/api/v1/pnr/go-live/status` || init?.method !== 'GET')
      throw new Error('Invalid PNR status request');
    const headers = new Headers(init.headers);
    headers.set('authorization', `Bearer ${ingressBearer}`);
    headers.set('x-api-key', operationsKey);
    return globalThis.fetch(input, { ...init, headers, redirect: 'error' });
  };
  return { ...config, fetchImpl };
}
const packetSchema = z.object({
  runbookId: z.literal(FNB_WORKER_ROLLOUT_ID),
  parameters: z.record(z.unknown()),
  correlationId: z.string().uuid(),
  confirmationPhrase: z.literal(`CONFIRM RUNBOOK EXECUTION: ${FNB_WORKER_ROLLOUT_ID}`),
  approvalEnvelope: approvalEnvelopeSchema,
}).strict().refine(value => value.approvalEnvelope.runbookId === value.runbookId
  && value.approvalEnvelope.correlationId === value.correlationId, 'Approval packet binding mismatch');

export async function readFnbWorkerApprovalPacket() {
  const file = await open(packetPath, 'r');
  try {
    const stats = await file.stat();
    if (!stats.isFile() || stats.size < 1 || stats.size > maximumPacketBytes)
      throw new Error('Invalid approval packet size');
    const buffer = Buffer.alloc(maximumPacketBytes + 1);
    let total = 0;
    while (total < buffer.length) {
      const { bytesRead } = await file.read(buffer, total, buffer.length - total, null);
      if (bytesRead === 0) break;
      total += bytesRead;
    }
    if (total > maximumPacketBytes) throw new Error('Approval packet grew beyond limit');
    return packetSchema.parse(JSON.parse(buffer.subarray(0, total).toString('utf8')));
  } finally { await file.close(); }
}

export async function runFnbWorkerLocalRunner(env: NodeJS.ProcessEnv = process.env): Promise<number> {
  let correlationId: string = randomUUID();
  let bus: ServiceBusClient | undefined;
  let dispatchStarted = false;
  let dispatchFinished = false;
  let report: ((event: FnbWorkerRolloutReport) => Promise<void>) | undefined;
  try {
    const tenantId = z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c').parse(env.EXECUTOR_TENANT_ID);
    const namespace = z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/).parse(env.SERVICE_BUS_NAMESPACE_FQDN);
    const webhook = z.string().url().parse(env.TEAMS_WEBHOOK_URL);
    const destination = new URL(webhook);
    if (destination.protocol !== 'https:' || destination.username || destination.password)
      throw new Error('HTTPS audit destination required');
    bus = new ServiceBusClient(namespace, new DefaultAzureCredential());
    const auditBus = bus;
    report = async event => {
      process.stdout.write(JSON.stringify({ ...event, source: 'fnb-worker-local-runner' }) + '\n');
      const sender = auditBus.createSender(topic);
      try {
        const outcomes = await Promise.allSettled([
          sender.sendMessages({ messageId: `${event.correlationId}:${event.eventType}:${randomUUID()}`,
            correlationId: event.correlationId, subject: event.eventType, contentType: 'application/json',
            body: { ...event, source: 'fnb-worker-local-runner' } }),
          postTeamsAlert(webhook, { correlationId: event.correlationId, severity: event.severity,
            topic, event: event.eventType, runbookId: event.runbookId, status: event.outcome }),
        ]);
        if (outcomes.some(outcome => outcome.status === 'rejected')) throw new Error('Runner audit unavailable');
      } finally { await sender.close(); }
    };
    const packet = await readFnbWorkerApprovalPacket();
    correlationId = packet.correlationId;
    const nonceStore = loadApprovalNonceStoreFromEnv(env.KORENET_APPROVAL_NONCE_TABLE_ENDPOINT,
      env.KORENET_APPROVAL_NONCE_TABLE_NAME);
    const receiptSigner = loadApprovalReceiptSignerFromEnv(env.KORENET_APPROVAL_RECEIPT_KEY_ID);
    loadTrustedAuthoritiesFromEnv(env.KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON);
    const preflight = loadFnbWorkerPreflight(env);
    dispatchStarted = true;
    const result = await dispatchLocalFnbWorkerRollout(packet.parameters, correlationId,
      packet.confirmationPhrase, packet.approvalEnvelope, {
        env, report, preflight, nonceStore, receiptSigner,
        currentAuthorities: async () => loadTrustedAuthoritiesFromEnv(env.KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON),
      });
    dispatchFinished = true;
    process.stdout.write(JSON.stringify({ source: 'fnb-worker-local-runner', runbookId: FNB_WORKER_ROLLOUT_ID,
      correlationId, tenantId, timestampUtc: new Date().toISOString(), status: result.status,
      result: result.stdoutTail, financialExecution: false }) + '\n');
    return result.status === 'COMPLETED' && result.exitCode === 0 ? 0 : 1;
  } catch {
    const failure: FnbWorkerRolloutReport = {
      correlationId, causationId: correlationId, tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
      runbookId: FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.local.entrypoint.failed',
      timestampUtc: new Date().toISOString(), severity: 'HIGH',
      outcome: dispatchStarted ? 'UNKNOWN_RECONCILE_BEFORE_RETRY' : 'NOT_STARTED',
      image: '', financialExecution: false,
    };
    process.stderr.write(JSON.stringify({ ...failure, source: 'fnb-worker-local-runner' }) + '\n');
    if (report) {
      try { await report(failure); }
      catch { process.stderr.write(JSON.stringify({ correlationId, eventType: 'fnb.worker.local.audit.failed',
        severity: 'HIGH', timestampUtc: new Date().toISOString(), source: 'fnb-worker-local-runner' }) + '\n'); }
    }
    return 1;
  } finally {
    if (bus) {
      try { await bus.close(); }
      catch {
        process.stderr.write(JSON.stringify({ correlationId, eventType: 'fnb.worker.local.cleanup.failed',
          severity: 'HIGH', timestampUtc: new Date().toISOString(), source: 'fnb-worker-local-runner',
          outcome: dispatchFinished ? 'RESULT_RECORDED_CLEANUP_FAILED' : 'RECONCILE_BEFORE_RETRY' }) + '\n');
      }
    }
  }
}

if (require.main === module) {
  void runFnbWorkerLocalRunner().then(code => { process.exitCode = code; }).catch(() => { process.exitCode = 1; });
}
