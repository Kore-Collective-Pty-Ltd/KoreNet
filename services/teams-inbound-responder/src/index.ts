/**
 * KoreNet Teams Inbound Responder
 * ================================
 *
 * The missing inbound-consumer leg of the Teams 2-way fabric.
 *
 *   mcp-graph-server  --(publish)-->  korenet-graph-events (Service Bus)
 *                                              |
 *                                              v  (THIS SERVICE — peek-lock consume)
 *                              teams-inbound-responder
 *                                              |
 *                       GET message via Graph -+-> reply backend (chat-gateway)
 *                                              |
 *                                              v  (POST reply into channel thread)
 *                                          Microsoft Teams
 *
 * mcp-graph-server has an explicit invariant that it never reads message
 * content and only forwards notifications to the bus for OTHER agents to
 * consume. This service is that consumer: it reads the message, asks a reply
 * backend for a response, and posts the answer back into the Teams thread.
 *
 * SAFETY / GOVERNANCE:
 *   - Read + reply only. NEVER triggers payments/settlements/runbooks.
 *   - Fail-closed: disabled unless INBOUND_RESPONDER_ENABLED === 'true'.
 *   - Loop-guarded: application-authored messages (including our own replies)
 *     are skipped by default (see parse.ts shouldReply).
 *   - Peek-lock discipline: every message is completed / abandoned (transient)
 *     / dead-lettered (permanent) — never silently dropped.
 *   - Every error is published to `korenet-infrastructure-errors` with a
 *     correlationId. Structured JSON logs throughout.
 *   - Auth: Workload Identity (DefaultAzureCredential). Requires Graph
 *     ChannelMessage.Read.All + ChannelMessage.Send and Azure Service Bus Data
 *     Receiver on korenet-graph-events + Data Sender on the error topic.
 */

import { DefaultAzureCredential, type TokenCredential } from '@azure/identity';
import { Client as GraphClient } from '@microsoft/microsoft-graph-client';
import { TokenCredentialAuthenticationProvider } from '@microsoft/microsoft-graph-client/authProviders/azureTokenCredentials/index.js';
import {
  ServiceBusClient,
  type ServiceBusReceivedMessage,
  type ServiceBusReceiver,
  type ServiceBusSender,
} from '@azure/service-bus';
import express from 'express';
import { v4 as uuidv4 } from 'uuid';

import {
  parseResource,
  shouldReply,
  htmlToText,
  isTransientError,
  type GraphBusEnvelope,
  type GraphChatMessage,
} from './parse.js';

// ---------------------------------------------------------------------------
// Structured logger
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: 'teams-inbound-responder',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

// ---------------------------------------------------------------------------
// Configuration (fail-closed)
// ---------------------------------------------------------------------------

const SB_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const GRAPH_EVENTS_TOPIC = process.env['GRAPH_EVENTS_TOPIC'] ?? 'korenet-graph-events';
const INBOUND_SUBSCRIPTION = process.env['GRAPH_INBOUND_SUBSCRIPTION'] ?? 'mcp-graph-inbound';
const ERROR_TOPIC = process.env['ERROR_TOPIC'] ?? 'korenet-infrastructure-errors';
const REPLY_BACKEND_URL = process.env['REPLY_BACKEND_URL'] ?? 'https://chat.korenet.cloud/api/chat/complete';
const REPLY_AGENT_ID = process.env['REPLY_AGENT_ID'] ?? 'benjii-prime';
const REPLY_BACKEND_TOKEN = process.env['REPLY_BACKEND_TOKEN']; // optional bearer
const RESPOND_TO_APPLICATIONS = process.env['RESPOND_TO_APPLICATIONS'] === 'true';
const SELF_APPLICATION_ID = process.env['SELF_APPLICATION_ID']; // our bot appId (loop guard)
// Backlog guard: do not reply to messages older than this (drain but don't
// answer). Protects against answering the queued historical backlog on first
// enable. Set to 0 to disable.
const STALE_AFTER_MINUTES = Number(process.env['STALE_AFTER_MINUTES'] ?? '15');
const REPLY_TIMEOUT_MS = Number(process.env['REPLY_TIMEOUT_MS'] ?? '60000');
const MAX_CONCURRENT = Number(process.env['MAX_CONCURRENT_MESSAGES'] ?? '4');
const PORT = Number(process.env['PORT'] ?? '8080');
// Fail-closed master switch. The service starts its HTTP health endpoint
// regardless, but only begins consuming the bus when explicitly enabled.
const ENABLED = process.env['INBOUND_RESPONDER_ENABLED'] === 'true';

if (!SB_NAMESPACE_FQDN) {
  log('startup', 'CRITICAL', 'SERVICE_BUS_NAMESPACE_FQDN env var is required');
  process.exit(1);
}

const credential: TokenCredential = new DefaultAzureCredential();

const graphClient = GraphClient.initWithMiddleware({
  authProvider: new TokenCredentialAuthenticationProvider(credential, {
    scopes: ['https://graph.microsoft.com/.default'],
  }),
});

const sbClient = new ServiceBusClient(SB_NAMESPACE_FQDN, credential);
const errorSender: ServiceBusSender = sbClient.createSender(ERROR_TOPIC);

// ---------------------------------------------------------------------------
// Error routing
// ---------------------------------------------------------------------------

async function publishError(
  correlationId: string,
  severity: Severity,
  code: string,
  errMessage: string,
  context?: Record<string, unknown>
): Promise<void> {
  try {
    await errorSender.sendMessages({
      body: {
        correlationId,
        severity,
        topic: ERROR_TOPIC,
        source: 'teams-inbound-responder',
        timestamp: new Date().toISOString(),
        error: { code, message: errMessage, category: 'infrastructure' },
        context: context ?? {},
      },
      contentType: 'application/json',
    });
  } catch (e) {
    // Never let error-publishing failure mask the original error — log loudly.
    log(correlationId, 'HIGH', 'failed to publish error to error topic', {
      code,
      publishError: e instanceof Error ? e.message : String(e),
    });
  }
}

// ---------------------------------------------------------------------------
// Reply backend
// ---------------------------------------------------------------------------

async function generateReply(correlationId: string, userText: string): Promise<string> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REPLY_TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { 'content-type': 'application/json', 'x-correlation-id': correlationId };
    if (REPLY_BACKEND_TOKEN) headers['authorization'] = `Bearer ${REPLY_BACKEND_TOKEN}`;
    const res = await fetch(REPLY_BACKEND_URL, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        agentId: REPLY_AGENT_ID,
        useMemory: false,
        messages: [{ role: 'user', content: userText }],
      }),
      signal: controller.signal,
    });
    if (!res.ok) {
      const err = new Error(`reply backend HTTP ${res.status}`);
      (err as { statusCode?: number }).statusCode = res.status;
      throw err;
    }
    const json = (await res.json()) as { content?: string };
    const content = (json.content ?? '').trim();
    if (!content) throw new Error('reply backend returned empty content');
    return content;
  } finally {
    clearTimeout(timer);
  }
}

// ---------------------------------------------------------------------------
// Message processing
// ---------------------------------------------------------------------------

async function processMessage(msg: ServiceBusReceivedMessage, receiver: ServiceBusReceiver): Promise<void> {
  const envelope = (msg.body ?? {}) as GraphBusEnvelope;
  const correlationId = envelope.correlationId ?? uuidv4();

  const ref = parseResource(envelope.resource);
  if (ref.kind !== 'channel') {
    // Mail / unknown are not answered in v1 — complete so they don't pile up.
    log(correlationId, 'LOW', 'skipping non-channel notification', { kind: ref.kind, resource: envelope.resource });
    await receiver.completeMessage(msg);
    return;
  }

  try {
    // 1) Read the message content (requires ChannelMessage.Read.All).
    const message = (await graphClient
      .api(`/teams/${ref.teamId}/channels/${ref.channelId}/messages/${ref.messageId}`)
      .get()) as GraphChatMessage;

    // 2) Loop guard + relevance.
    const decision = shouldReply(message, {
      respondToApplications: RESPOND_TO_APPLICATIONS,
      selfApplicationId: SELF_APPLICATION_ID,
      maxAgeMinutes: STALE_AFTER_MINUTES,
    });
    if (!decision.reply) {
      log(correlationId, 'LOW', 'not replying', { reason: decision.reason, messageId: ref.messageId });
      await receiver.completeMessage(msg);
      return;
    }

    // 3) Generate the reply.
    const userText = htmlToText(message.body?.content);
    const reply = await generateReply(correlationId, userText);

    // 4) Post the reply into the channel thread (requires ChannelMessage.Send).
    await graphClient
      .api(`/teams/${ref.teamId}/channels/${ref.channelId}/messages/${ref.messageId}/replies`)
      .post({ body: { contentType: 'html', content: escapeHtml(reply) } });

    log(correlationId, 'LOW', 'replied to Teams message', {
      teamId: ref.teamId,
      channelId: ref.channelId,
      messageId: ref.messageId,
      replyChars: reply.length,
    });
    await receiver.completeMessage(msg);
  } catch (err) {
    const errMessage = err instanceof Error ? err.message : String(err);
    const transient = isTransientError(err);
    await publishError(correlationId, transient ? 'MEDIUM' : 'HIGH',
      transient ? 'INBOUND_REPLY_TRANSIENT' : 'INBOUND_REPLY_FAILED', errMessage,
      { teamId: ref.teamId, channelId: ref.channelId, messageId: ref.messageId, transient });
    if (transient) {
      log(correlationId, 'MEDIUM', 'transient failure — abandoning for redelivery', { errMessage });
      await receiver.abandonMessage(msg);
    } else {
      log(correlationId, 'HIGH', 'permanent failure — dead-lettering', { errMessage });
      await receiver.deadLetterMessage(msg, { deadLetterReason: 'inbound-reply-failed', deadLetterErrorDescription: errMessage.slice(0, 4000) });
    }
  }
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\n/g, '<br/>');
}

// ---------------------------------------------------------------------------
// Bootstrap
// ---------------------------------------------------------------------------

let consuming = false;

function startConsumer(): void {
  const receiver = sbClient.createReceiver(GRAPH_EVENTS_TOPIC, INBOUND_SUBSCRIPTION, {
    receiveMode: 'peekLock',
    maxAutoLockRenewalDurationInMs: REPLY_TIMEOUT_MS + 30_000,
  });
  receiver.subscribe(
    {
      processMessage: (m) => processMessage(m, receiver),
      processError: async (args) => {
        log('sb-processError', 'HIGH', 'Service Bus receiver error', {
          errorSource: args.errorSource,
          entityPath: args.entityPath,
          error: args.error?.message,
        });
        await publishError('sb-processError', 'HIGH', 'SB_RECEIVER_ERROR', args.error?.message ?? 'unknown', {
          errorSource: args.errorSource,
          entityPath: args.entityPath,
        });
      },
    },
    { maxConcurrentCalls: MAX_CONCURRENT, autoCompleteMessages: false }
  );
  consuming = true;
  log('startup', 'LOW', 'inbound consumer started', {
    topic: GRAPH_EVENTS_TOPIC,
    subscription: INBOUND_SUBSCRIPTION,
    maxConcurrent: MAX_CONCURRENT,
    staleAfterMinutes: STALE_AFTER_MINUTES,
    replyBackend: REPLY_BACKEND_URL,
    replyAgentId: REPLY_AGENT_ID,
  });
}

function startHealthServer(): void {
  const app = express();
  const ok = (_req: express.Request, res: express.Response) =>
    res.status(200).json({ status: consuming ? 'ok' : 'idle', service: 'teams-inbound-responder', enabled: ENABLED });
  app.get('/health', ok);
  app.get('/healthz', ok);
  app.get('/readyz', (_req, res) =>
    res.status(ENABLED && consuming ? 200 : 503).json({ status: consuming ? 'ready' : 'not-consuming', enabled: ENABLED }));
  app.listen(PORT, () => log('startup', 'LOW', `health endpoint listening on :${PORT}`));
}

async function shutdown(): Promise<void> {
  log('shutdown', 'LOW', 'draining and closing Service Bus client');
  try {
    await sbClient.close();
  } catch {
    /* best effort */
  }
  process.exit(0);
}

process.on('SIGTERM', () => void shutdown());
process.on('SIGINT', () => void shutdown());

startHealthServer();
if (ENABLED) {
  startConsumer();
} else {
  log('startup', 'MEDIUM', 'INBOUND_RESPONDER_ENABLED != true — consumer NOT started (fail-closed). Health endpoint only.');
}
