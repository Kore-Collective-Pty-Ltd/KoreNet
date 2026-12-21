/**
 * KoreNet MCP Eventbus Server
 *
 * Exposes the following tools for the KoreNet Service Bus:
 *
 *   WRITE:
 *     eventbus.publish      — publish a structured event/error to a topic.
 *
 *   READ (peek-lock receive + ack/nack flow):
 *     eventbus.peek         — non-destructive peek of up to N messages on a
 *                             subscription. Does not acquire a lock; messages
 *                             remain visible to other consumers.
 *     eventbus.receive      — peek-lock receive of up to N messages on a
 *                             subscription. Returned messages carry a
 *                             lockToken that MUST be completed, abandoned, or
 *                             dead-lettered within the lock duration.
 *     eventbus.complete     — ack a previously-received message by lockToken.
 *     eventbus.abandon      — nack a previously-received message; returns it
 *                             to the subscription queue immediately.
 *     eventbus.deadletter   — explicit DLQ for a previously-received message
 *                             (poison message handling).
 *
 * Authentication: Workload Identity (DefaultAzureCredential) — no secrets in code.
 *
 * Error routing contract:
 *   payment-*     → korenet-payment-errors
 *   settlement-*  → korenet-settlement-errors
 *   compliance-*  → korenet-compliance-errors
 *   infra-*       → korenet-infrastructure-errors
 *   vault-*|auth-* → korenet-vault-errors
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { ServiceBusClient } from '@azure/service-bus';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';

import { ReceiverRegistry, serializeMessage } from './receivers.js';
import {
  authorizeRelayIngest,
  createEntraTokenVerifier,
  evaluateRelayReadiness,
  INFRASTRUCTURE_ERROR_TOPIC,
  type RelayFailureKind,
} from './relayReadiness.js';
import { createToolFailureResult } from './toolFailureResult.js';


type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};
// ---------------------------------------------------------------------------
// Structured logger (JSON, no console.log in production paths)
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

interface LogEntry {
  timestamp: string;
  source: string;
  correlationId: string;
  severity: Severity;
  message: string;
  data?: unknown;
}

function log(entry: Omit<LogEntry, 'timestamp' | 'source'>): void {
  const line: LogEntry = {
    timestamp: new Date().toISOString(),
    source: 'mcp-eventbus-server',
    ...entry,
  };
  process.stdout.write(JSON.stringify(line) + '\n');
}

// ---------------------------------------------------------------------------
// Error description — never surface an empty reason. The @azure/service-bus
// SDK throws ServiceBusError instances whose `.message` can be empty for
// conditions like MessagingEntityNotFound / Unauthorized; the real reason
// lives in `.code` / `.name`. Collapsing to `err.message` alone silently
// hides the failure (violates the "no silent failures" doctrine).
// ---------------------------------------------------------------------------
function describeError(err: unknown): string {
  if (err instanceof Error) {
    // ServiceBusError carries a `.code` (e.g. 'MessagingEntityNotFound').
    const code = (err as { code?: unknown }).code;
    const parts = [
      err.name && err.name !== 'Error' ? err.name : undefined,
      code !== undefined && code !== null ? `code=${String(code)}` : undefined,
      err.message && err.message.trim().length > 0 ? err.message : undefined,
    ].filter((p): p is string => typeof p === 'string' && p.length > 0);
    if (parts.length > 0) return parts.join(' ');
    // Last resort: enumerable own props, then the default string form.
    try {
      const json = JSON.stringify(err, Object.getOwnPropertyNames(err));
      if (json && json !== '{}') return `${err.name || 'Error'} ${json}`;
    } catch {
      /* fall through */
    }
    return err.name || 'Error (no message)';
  }
  const s = String(err);
  return s.length > 0 ? s : 'unknown non-Error thrown';
}

// ---------------------------------------------------------------------------
// Configuration (from env — no hardcoded values)
// ---------------------------------------------------------------------------

const SB_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
if (!SB_NAMESPACE_FQDN) {
  log({ correlationId: 'startup', severity: 'CRITICAL', message: 'SERVICE_BUS_NAMESPACE_FQDN env var is required' });
  process.exit(1);
}

const KORENET_EVENT_TOPICS = [
  'quest-decision-log',
  'quest-campaign-events',
  'korenet-payment-errors',
  'korenet-settlement-errors',
  'korenet-compliance-errors',
  'korenet-infrastructure-errors',
  'korenet-vault-errors',
  'sentinel-events',
  'korenet-graph-events',
  'korenet-github-events',
  // Sovereign institution mesh + vault tiers
  'institution-bpm-events',
  'korenet-registry-events',
  'vault-events',
  'royal-vault-events',
  'corporate-vault-events',
  'sovereign-vault-events',
  'control-plane-events',
  'ledger-events',
  'ull-events',
  'settlement-events',
  'global-infinity-mesh-events',
  'infinity-vortex-events',
  'global-mesh-events',
  'quantum-satellite-mesh-events',
  'korenet-infrastructure-events',
  'toggle-events',
  'corridor-events',
  'connector-events',
  'nostro-events',
  'agent-fleet-events',
  'operations-events',
  'korenet-ops-events',
  'royal.treasury.settled',
  'sovereign.operation.executed',
  'sovereign.genesis.complete',
  'omega777-mesh-events',
  'grpc-events',
] as const;

const VALID_TOPICS = new Set<string>(KORENET_EVENT_TOPICS);

// ---------------------------------------------------------------------------
// Service Bus client (Workload Identity)
// ---------------------------------------------------------------------------

const credential = new DefaultAzureCredential();
const sbClient = new ServiceBusClient(SB_NAMESPACE_FQDN, credential, {
  retryOptions: { maxRetries: 1, timeoutInMs: 5000, maxRetryDelayInMs: 2000 },
});

const ENTRA_TENANT_ID = process.env['AZURE_TENANT_ID'] ?? '';
const ENTRA_JWT_AUDIENCE = process.env['ENTRA_JWT_AUDIENCE'] ?? 'api://korenet-fleet';
// Optional caller allowlist for POST /error-relay (AAD client ids / appids of
// permitted senders, e.g. the APIM managed identity). Empty = any verified
// korenet-fleet token may ingest error telemetry.
const APIM_ERROR_RELAY_CLIENT_IDS = (process.env['APIM_ERROR_RELAY_CLIENT_IDS'] ?? '')
  .split(',')
  .map((value) => value.trim())
  .filter((value) => value.length > 0);
let relayTokenVerifier: ((token: string) => Promise<unknown>) | undefined;
try {
  relayTokenVerifier = createEntraTokenVerifier(ENTRA_TENANT_ID, ENTRA_JWT_AUDIENCE);
} catch (error: unknown) {
  log({
    correlationId: 'startup',
    severity: 'CRITICAL',
    message: `APIM error-relay authentication is not configured: ${describeError(error)}`,
  });
}

async function probeInfrastructureErrorTopic(correlationId: string): Promise<void> {
  const sender = sbClient.createSender(INFRASTRUCTURE_ERROR_TOPIC);
  try {
    const timestamp = new Date().toISOString();
    await sender.sendMessages({
      body: {
        eventType: 'apim.error-relay.preflight',
        correlationId,
        causationId: correlationId,
        tenantId: ENTRA_TENANT_ID,
        severity: 'LOW',
        topic: INFRASTRUCTURE_ERROR_TOPIC,
        source: 'mcp-eventbus-server',
        timestamp,
        diagnosticOnly: true,
        movesMoney: false,
      },
      contentType: 'application/json',
      correlationId,
      messageId: correlationId,
      subject: 'apim.error-relay.preflight',
      applicationProperties: {
        correlationId,
        causationId: correlationId,
        tenantId: ENTRA_TENANT_ID,
        severity: 'LOW',
        topic: INFRASTRUCTURE_ERROR_TOPIC,
        source: 'mcp-eventbus-server',
        diagnosticOnly: true,
      },
    });
  } finally {
    await sender.close();
  }
}

function recordRelayFailure(
  kind: RelayFailureKind,
  correlationId: string,
  error: unknown
): void {
  log({
    correlationId,
    severity: kind === 'authentication' ? 'HIGH' : 'CRITICAL',
    message: `APIM error-relay failure (${kind}): ${describeError(error)}`,
  });
}

function stringField(source: Record<string, unknown>, name: string): string | undefined {
  const value = source[name];
  return typeof value === 'string' && value.length > 0 ? value : undefined;
}

async function publishGatewayErrorEvent(
  correlationId: string,
  detail: Record<string, unknown>,
  callerId: string | undefined
): Promise<void> {
  const sender = sbClient.createSender(INFRASTRUCTURE_ERROR_TOPIC);
  try {
    const timestamp = new Date().toISOString();
    const lastError = detail['lastError'];
    const body = {
      eventType: 'apim.gateway.error',
      correlationId,
      causationId: correlationId,
      tenantId: ENTRA_TENANT_ID,
      severity: 'HIGH',
      topic: INFRASTRUCTURE_ERROR_TOPIC,
      source: 'apim',
      callerId: callerId ?? null,
      apiId: stringField(detail, 'apiId') ?? null,
      operationId: stringField(detail, 'operationId') ?? null,
      productId: stringField(detail, 'productId') ?? null,
      statusCode: stringField(detail, 'statusCode') ?? null,
      lastError: typeof lastError === 'string' ? lastError : (lastError ?? null),
      timestamp,
      diagnosticOnly: false,
      movesMoney: false,
      detail,
    };
    const applicationProperties: Record<string, string> = {
      correlationId,
      causationId: correlationId,
      tenantId: ENTRA_TENANT_ID,
      severity: 'HIGH',
      topic: INFRASTRUCTURE_ERROR_TOPIC,
      source: 'apim',
      eventType: 'apim.gateway.error',
    };
    const apiId = stringField(detail, 'apiId');
    if (apiId) applicationProperties['apiId'] = apiId;
    await sender.sendMessages({
      body,
      contentType: 'application/json',
      correlationId,
      messageId: uuidv4(),
      subject: 'apim.gateway.error',
      applicationProperties,
    });
  } finally {
    await sender.close();
  }
}

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------


const PublishInputSchema = z.object({
  topic: z.enum(KORENET_EVENT_TOPICS),
  payload: z.object({}).passthrough().describe('Arbitrary JSON payload object to include in the event'),
  correlationId: z.string().uuid().optional(),
  causationId: z.string().uuid().optional(),
  severity: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']).default('MEDIUM'),
});


// ---------------------------------------------------------------------------
// Receiver registry (see ./receivers.ts)
// ---------------------------------------------------------------------------

const receiverRegistry = new ReceiverRegistry(sbClient);

export async function shutdownReceivers(): Promise<void> {
  await receiverRegistry.shutdown((key, err) => {
    log({
      correlationId: 'shutdown',
      severity: 'MEDIUM',
      message: `failed to close receiver '${key}': ${err instanceof Error ? err.message : String(err)}`,
    });
  });
}

// ---------------------------------------------------------------------------
// eventbus.peek — non-destructive read
// ---------------------------------------------------------------------------

const PeekInputSchema = z.object({
  topic: z.enum(KORENET_EVENT_TOPICS),
  subscriptionName: z.string().min(1).max(50),
  maxMessages: z.number().int().min(1).max(100).default(10),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// eventbus.receive — peek-lock receive
// ---------------------------------------------------------------------------

const ReceiveInputSchema = z.object({
  topic: z.enum(KORENET_EVENT_TOPICS),
  subscriptionName: z.string().min(1).max(50),
  maxMessages: z.number().int().min(1).max(100).default(10),
  maxWaitMs: z.number().int().min(0).max(60_000).default(5_000),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// eventbus.complete — ack a peek-locked message
// ---------------------------------------------------------------------------

const CompleteInputSchema = z.object({
  topic: z.enum(KORENET_EVENT_TOPICS),
  subscriptionName: z.string().min(1).max(50),
  lockToken: z.string().min(1),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// eventbus.abandon — nack a peek-locked message (returns to queue)
// ---------------------------------------------------------------------------

const AbandonInputSchema = z.object({
  topic: z.enum(KORENET_EVENT_TOPICS),
  subscriptionName: z.string().min(1).max(50),
  lockToken: z.string().min(1),
  reason: z.string().min(1).max(500).optional(),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// eventbus.deadletter — explicit DLQ a peek-locked message (poison)
// ---------------------------------------------------------------------------

const DeadLetterInputSchema = z.object({
  topic: z.enum(KORENET_EVENT_TOPICS),
  subscriptionName: z.string().min(1).max(50),
  lockToken: z.string().min(1),
  reason: z.string().min(1).max(500),
  description: z.string().min(1).max(4096).optional(),
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// Health endpoint (for liveness/readiness probes)
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'mcp-eventbus-server',
    version: '1.2.0',
  });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'eventbus_publish',
    'Publish a structured event/error to the specified KoreNet Service Bus topic.',
    PublishInputSchema.shape,
    async (input: z.infer<typeof PublishInputSchema>) => {
      const correlationId = input.correlationId ?? uuidv4();
      const causationId = input.causationId ?? correlationId;
      if (!VALID_TOPICS.has(input.topic)) {
        return createToolFailureResult(
          'eventbus.publish', correlationId, { topic: input.topic },
          new Error(`topic '${input.topic}' is not in the KoreNet allowlist`),
        );
      }
      const sender = sbClient.createSender(input.topic);

      const message = {
        correlationId,
        causationId,
        severity: input.severity,
        topic: input.topic,
        source: 'mcp-eventbus-server',
        timestamp: new Date().toISOString(),
        ...input.payload,
      };

      try {
        await sender.sendMessages({
          body: message,
          contentType: 'application/json',
          correlationId,
          applicationProperties: {
            correlationId,
            causationId,
            severity: input.severity,
            topic: input.topic,
            source: 'mcp-eventbus-server',
          },
        });

        log({
          correlationId,
          severity: input.severity,
          message: `Published to ${input.topic}`,
          data: { topic: input.topic },
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId,
                topic: input.topic,
                severity: input.severity,
                timestamp: message.timestamp,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const errorMessage = describeError(err);
        log({
          correlationId,
          severity: 'CRITICAL',
          message: `Failed to publish to ${input.topic}: ${errorMessage}`,
        });
        return createToolFailureResult('eventbus.publish', correlationId, { topic: input.topic }, err);
      } finally {
        await sender.close();
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'eventbus_peek',
    'Non-destructively peek up to N messages from a KoreNet Service Bus subscription. Does not acquire a lock; messages remain visible to other consumers and to subsequent eventbus.receive calls.',
    PeekInputSchema.shape,
    async (input: z.infer<typeof PeekInputSchema>) => {
      const correlationId = input.correlationId ?? uuidv4();
      if (!VALID_TOPICS.has(input.topic)) {
        return createToolFailureResult(
          'eventbus.peek', correlationId, { topic: input.topic, subscriptionName: input.subscriptionName },
          new Error(`topic '${input.topic}' is not in the KoreNet allowlist`),
        );
      }
      const { receiver } = receiverRegistry.getOrCreate(input.topic, input.subscriptionName);
      try {
        const messages = await receiver.peekMessages(input.maxMessages);
        const serialized = messages.map((m) => serializeMessage(m, { includeLockToken: false }));
        log({
          correlationId,
          severity: 'LOW',
          message: `Peeked ${messages.length} message(s) from ${input.topic}/${input.subscriptionName}`,
          data: { topic: input.topic, subscriptionName: input.subscriptionName, count: messages.length },
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId,
                topic: input.topic,
                subscriptionName: input.subscriptionName,
                messageCount: messages.length,
                messages: serialized,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const errorMessage = describeError(err);
        log({
          correlationId,
          severity: 'CRITICAL',
          message: `eventbus.peek failed for ${input.topic}/${input.subscriptionName}: ${errorMessage}`,
        });
        return createToolFailureResult(
          'eventbus.peek',
          correlationId,
          { topic: input.topic, subscriptionName: input.subscriptionName },
          err,
        );
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'eventbus_receive',
    'Peek-lock receive up to N messages from a KoreNet Service Bus subscription. Each returned message carries a `lockToken` that the caller MUST pass to eventbus.complete (ack), eventbus.abandon (nack), or eventbus.deadletter (DLQ) within the lock duration. Lock duration is configured on the subscription itself (default 30s).',
    ReceiveInputSchema.shape,
    async (input: z.infer<typeof ReceiveInputSchema>) => {
      const correlationId = input.correlationId ?? uuidv4();
      if (!VALID_TOPICS.has(input.topic)) {
        return createToolFailureResult(
          'eventbus.receive', correlationId, { topic: input.topic, subscriptionName: input.subscriptionName },
          new Error(`topic '${input.topic}' is not in the KoreNet allowlist`),
        );
      }
      const state = receiverRegistry.getOrCreate(input.topic, input.subscriptionName);
      try {
        const messages = await state.receiver.receiveMessages(input.maxMessages, {
          maxWaitTimeInMs: input.maxWaitMs,
        });
        receiverRegistry.registerLockedMessages(state, messages);
        const serialized = messages.map((m) => serializeMessage(m, { includeLockToken: true }));
        log({
          correlationId,
          severity: 'LOW',
          message: `Received ${messages.length} message(s) from ${input.topic}/${input.subscriptionName}`,
          data: { topic: input.topic, subscriptionName: input.subscriptionName, count: messages.length },
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId,
                topic: input.topic,
                subscriptionName: input.subscriptionName,
                messageCount: messages.length,
                messages: serialized,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const errorMessage = describeError(err);
        log({
          correlationId,
          severity: 'CRITICAL',
          message: `eventbus.receive failed for ${input.topic}/${input.subscriptionName}: ${errorMessage}`,
        });
        return createToolFailureResult(
          'eventbus.receive', correlationId,
          { topic: input.topic, subscriptionName: input.subscriptionName }, err,
        );
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'eventbus_complete',
    'Acknowledge (complete) a previously peek-locked message. The message will be removed from the subscription queue. The lockToken must match a message previously returned by eventbus.receive on this server instance.',
    CompleteInputSchema.shape,
    async (input: z.infer<typeof CompleteInputSchema>) => {
      const correlationId = input.correlationId ?? uuidv4();
      if (!VALID_TOPICS.has(input.topic)) {
        return createToolFailureResult(
          'eventbus.complete', correlationId, { topic: input.topic, subscriptionName: input.subscriptionName },
          new Error(`topic '${input.topic}' is not in the KoreNet allowlist`),
        );
      }
      try {
        const { state, message } = receiverRegistry.takeLockedMessage(
          input.topic, input.subscriptionName, input.lockToken
        );
        await state.receiver.completeMessage(message);
        receiverRegistry.releaseLockedMessage(state, input.lockToken);
        log({
          correlationId,
          severity: 'LOW',
          message: `Completed message on ${input.topic}/${input.subscriptionName}`,
          data: { topic: input.topic, subscriptionName: input.subscriptionName, lockToken: input.lockToken },
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId,
                topic: input.topic,
                subscriptionName: input.subscriptionName,
                lockToken: input.lockToken,
                action: 'completed',
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const errorMessage = describeError(err);
        log({
          correlationId,
          severity: 'CRITICAL',
          message: `eventbus.complete failed for ${input.topic}/${input.subscriptionName}: ${errorMessage}`,
        });
        return createToolFailureResult(
          'eventbus.complete', correlationId,
          { topic: input.topic, subscriptionName: input.subscriptionName, lockToken: input.lockToken }, err,
        );
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'eventbus_abandon',
    'Abandon (nack) a previously peek-locked message. The message returns to the subscription queue and becomes immediately available to other consumers. Use this for transient/retryable failures.',
    AbandonInputSchema.shape,
    async (input: z.infer<typeof AbandonInputSchema>) => {
      const correlationId = input.correlationId ?? uuidv4();
      if (!VALID_TOPICS.has(input.topic)) {
        return createToolFailureResult(
          'eventbus.abandon', correlationId, { topic: input.topic, subscriptionName: input.subscriptionName },
          new Error(`topic '${input.topic}' is not in the KoreNet allowlist`),
        );
      }
      try {
        const { state, message } = receiverRegistry.takeLockedMessage(
          input.topic, input.subscriptionName, input.lockToken
        );
        if (input.reason) {
          await state.receiver.abandonMessage(message, { abandonReason: input.reason });
        } else {
          await state.receiver.abandonMessage(message);
        }
        receiverRegistry.releaseLockedMessage(state, input.lockToken);
        log({
          correlationId,
          severity: 'MEDIUM',
          message: `Abandoned message on ${input.topic}/${input.subscriptionName}${input.reason ? `: ${input.reason}` : ''}`,
          data: { topic: input.topic, subscriptionName: input.subscriptionName, lockToken: input.lockToken, reason: input.reason },
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId,
                topic: input.topic,
                subscriptionName: input.subscriptionName,
                lockToken: input.lockToken,
                action: 'abandoned',
                reason: input.reason,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const errorMessage = describeError(err);
        log({
          correlationId,
          severity: 'CRITICAL',
          message: `eventbus.abandon failed for ${input.topic}/${input.subscriptionName}: ${errorMessage}`,
        });
        return createToolFailureResult(
          'eventbus.abandon', correlationId,
          { topic: input.topic, subscriptionName: input.subscriptionName, lockToken: input.lockToken }, err,
        );
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'eventbus_deadletter',
    'Explicitly dead-letter a previously peek-locked message. The message moves to the subscription\'s DLQ and will NOT be redelivered. Use this for poison messages, schema violations, or any payload the consumer cannot ever process.',
    DeadLetterInputSchema.shape,
    async (input: z.infer<typeof DeadLetterInputSchema>) => {
      const correlationId = input.correlationId ?? uuidv4();
      if (!VALID_TOPICS.has(input.topic)) {
        return createToolFailureResult(
          'eventbus.deadletter', correlationId, { topic: input.topic, subscriptionName: input.subscriptionName },
          new Error(`topic '${input.topic}' is not in the KoreNet allowlist`),
        );
      }
      try {
        const { state, message } = receiverRegistry.takeLockedMessage(
          input.topic, input.subscriptionName, input.lockToken
        );
        await state.receiver.deadLetterMessage(message, {
          deadLetterReason: input.reason,
          deadLetterErrorDescription: input.description ?? '',
        });
        receiverRegistry.releaseLockedMessage(state, input.lockToken);
        log({
          correlationId,
          severity: 'HIGH',
          message: `Dead-lettered message on ${input.topic}/${input.subscriptionName}: ${input.reason}`,
          data: {
            topic: input.topic,
            subscriptionName: input.subscriptionName,
            lockToken: input.lockToken,
            reason: input.reason,
            description: input.description,
          },
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId,
                topic: input.topic,
                subscriptionName: input.subscriptionName,
                lockToken: input.lockToken,
                action: 'dead-lettered',
                reason: input.reason,
                description: input.description,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const errorMessage = describeError(err);
        log({
          correlationId,
          severity: 'CRITICAL',
          message: `eventbus.deadletter failed for ${input.topic}/${input.subscriptionName}: ${errorMessage}`,
        });
        return createToolFailureResult(
          'eventbus.deadletter', correlationId,
          { topic: input.topic, subscriptionName: input.subscriptionName, lockToken: input.lockToken }, err,
        );
      }
    }
  );

  return mcpServer;
}

function isInitializeRequestBody(body: unknown): boolean {
  if (Array.isArray(body)) {
    return body.some(isInitializeRequestBody);
  }
  if (body === null || typeof body !== 'object') {
    return false;
  }
  return (body as { method?: unknown }).method === 'initialize';
}

async function handleMcpHttpRequest(
  sessions: Map<string, StatefulMcpSession>,
  req: Request,
  res: Response
): Promise<void> {
  const sessionId = req.header('mcp-session-id');
  let session: StatefulMcpSession | undefined;

  if (sessionId) {
    session = sessions.get(sessionId);
    if (!session) {
      res.status(404).json({
        jsonrpc: '2.0',
        error: { code: -32001, message: 'Session not found' },
        id: null,
      });
      return;
    }
  } else if (req.method === 'POST' && isInitializeRequestBody(req.body)) {
    const server = createMcpServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: () => uuidv4(),
      onsessioninitialized: (newSessionId) => {
        sessions.set(newSessionId, { server, transport });
      },
      onsessionclosed: (closedSessionId) => {
        sessions.delete(closedSessionId);
      },
    });

    transport.onclose = () => {
      if (transport.sessionId) {
        sessions.delete(transport.sessionId);
      }
    };

    session = { server, transport };
    try {
      await server.connect(transport);
    } catch (connectErr: unknown) {
      sessions.delete(transport.sessionId ?? '');
      await transport.close().catch(() => undefined);
      res.status(500).json({
        jsonrpc: '2.0',
        error: { code: -32603, message: 'Internal error: transport connect failed' },
        id: null,
      });
      return;
    }
  } else {
    res.status(400).json({
      jsonrpc: '2.0',
      error: { code: -32000, message: 'Bad Request: Mcp-Session-Id header is required' },
      id: null,
    });
    return;
  }

  await session.transport.handleRequest(req, res, req.body);
}

function ensureStreamableMcpAcceptHeader(req: Request): void {
  const rawAccept = req.headers['accept'];
  const values = Array.isArray(rawAccept) ? rawAccept.flatMap((v) => v.split(',')) : typeof rawAccept === 'string' ? rawAccept.split(',') : [];
  const normalized = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
  if (normalized.some((v) => v.includes('application/json')) && normalized.some((v) => v.includes('text/event-stream'))) return;
  const merged = Array.from(new Set([...values.map((v) => v.trim()).filter(Boolean), 'application/json', 'text/event-stream']));
  const accept = merged.join(', ');
  req.headers['accept'] = accept;
  const rh = req.rawHeaders;
  let patched = false;
  for (let i = 0; i < rh.length; i += 2) { if (rh[i]?.toLowerCase() === 'accept') { rh[i + 1] = accept; patched = true; break; } }
  if (!patched) { rh.push('accept', accept); }
}

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

app.get(['/health', '/healthz'], (_req, res) => {
  res.status(200).json({ status: 'ok', service: 'mcp-eventbus-server', timestamp: new Date().toISOString() });
});

app.get('/readyz', (_req, res) => {
  // Verify Service Bus client is configured
  if (!SB_NAMESPACE_FQDN) {
    return res.status(503).json({ status: 'not ready', reason: 'SERVICE_BUS_NAMESPACE_FQDN not set' });
  }
  return res.status(200).json({ status: 'ready', service: 'mcp-eventbus-server' });
});

app.get('/error-relay/readyz', async (req, res) => {
  const inboundCorrelationId = req.header('x-correlation-id');
  const correlationId = z.string().uuid().safeParse(inboundCorrelationId).success
    ? inboundCorrelationId as string
    : uuidv4();
  const result = await evaluateRelayReadiness(
    req.header('authorization'),
    correlationId,
    {
      configured: relayTokenVerifier !== undefined,
      verifyToken: relayTokenVerifier ?? (async () => { throw new Error('Relay token verifier unavailable'); }),
      probeTopic: probeInfrastructureErrorTopic,
      recordFailure: recordRelayFailure,
    }
  );
  res.setHeader('x-correlation-id', correlationId);
  return res.status(result.status).json(result.body);
});

const RelayEventBodySchema = z.record(z.string(), z.unknown());

app.post('/error-relay', express.json({ limit: '64kb' }), async (req, res) => {
  const inboundCorrelationId = req.header('x-correlation-id');
  const correlationId = z.string().uuid().safeParse(inboundCorrelationId).success
    ? inboundCorrelationId as string
    : uuidv4();
  res.setHeader('x-correlation-id', correlationId);

  const decision = await authorizeRelayIngest(
    req.header('authorization'),
    correlationId,
    {
      configured: relayTokenVerifier !== undefined,
      verifyToken: relayTokenVerifier ?? (async () => { throw new Error('Relay token verifier unavailable'); }),
      allowedClientIds: APIM_ERROR_RELAY_CLIENT_IDS,
      recordFailure: recordRelayFailure,
    }
  );
  if (decision.status !== 200) {
    return res.status(decision.status).json(decision.body);
  }

  const parsed = RelayEventBodySchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({
      accepted: false,
      topic: INFRASTRUCTURE_ERROR_TOPIC,
      correlationId,
      reason: 'invalid-body',
    });
  }

  try {
    await publishGatewayErrorEvent(correlationId, parsed.data, decision.callerId);
  } catch (error: unknown) {
    recordRelayFailure('infrastructure', correlationId, error);
    return res.status(503).json({
      accepted: false,
      topic: INFRASTRUCTURE_ERROR_TOPIC,
      correlationId,
      reason: 'topic-unavailable',
    });
  }

  return res.status(202).json({
    accepted: true,
    topic: INFRASTRUCTURE_ERROR_TOPIC,
    correlationId,
  });
});

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';

  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    const sessions = new Map<string, StatefulMcpSession>();
    app.all('/mcp', async (req, res, next) => {
      try {
        ensureStreamableMcpAcceptHeader(req);
        await handleMcpHttpRequest(sessions, req, res);
      } catch (err: unknown) {
        next(err);
      }
    });
  } else {
    const server = createMcpServer();
    const transport = new StdioServerTransport();
    await server.connect(transport);
  }

  app.listen(PORT, () => {
    log({ correlationId: 'startup', severity: 'LOW', message: `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}` });
  });

  log({ correlationId: 'startup', severity: 'LOW', message: 'mcp-eventbus-server started' });
}

for (const sig of ['SIGINT', 'SIGTERM'] as const) {
  process.on(sig, () => {
    log({ correlationId: 'shutdown', severity: 'LOW', message: `received ${sig}, closing receivers` });
    shutdownReceivers()
      .catch((err: unknown) => {
        log({
          correlationId: 'shutdown',
          severity: 'MEDIUM',
          message: `error during shutdown: ${err instanceof Error ? err.message : String(err)}`,
        });
      })
      .finally(() => {
        process.exit(0);
      });
  });
}

main().catch((err: unknown) => {
  log({
    correlationId: 'startup',
    severity: 'CRITICAL',
    message: `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`,
  });
  process.exit(1);
});
