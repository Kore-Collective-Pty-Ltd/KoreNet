/**
 * KoreNet MCP Graph Server
 *
 * Exposes Microsoft Graph tools for KoreNet:
 *
 *   WRITE:
 *     msgraph.postTeamsMessage         — post an operational alert to Teams.
 *     msgraph.subscribeToChannel       — create a Graph change-notification
 *                                        subscription for a Teams channel's
 *                                        messages, with the inbound webhook
 *                                        pointed at this server's
 *                                        /api/graph/notifications endpoint.
 *     msgraph.subscribeToOpsMailbox    — create a Graph change-notification
 *                                        subscription for the ops mailbox Inbox.
 *     msgraph.renewSubscription        — PATCH an existing subscription with
 *                                        a new expirationDateTime so it
 *                                        survives the Graph resource cap.
 *     msgraph.deleteSubscription       — DELETE a subscription.
 *
 *   READ:
 *     msgraph.listSubscriptions        — list the subscriptions currently
 *                                        owned by this app registration.
 *
 *   INBOUND HTTP (not an MCP tool):
 *     POST /api/graph/notifications    — Graph webhook target. Handles both
 *                                        the validationToken challenge and
 *                                        ChangeNotification batches; each
 *                                        accepted notification is published
 *                                        to the Service Bus topic
 *                                        `korenet-graph-events`.
 *
 * Authentication: Workload Identity (DefaultAzureCredential). Graph requires
 * application permissions: ChannelMessage.Send + Mail.ReadWrite + Mail.Send +
 * Subscription.ReadWrite.All (admin consent). Service Bus requires Azure Service
 * Bus Data Sender on the
 * `korenet-graph-events` topic. NOTE: msgraph.sendMail requires the Mail.Send
 * application permission with admin consent (fleet gated-pack step G1); it fails
 * closed until that consent is granted.
 *
 * INVARIANT: This server only sends Teams messages and manages its own Graph
 * subscriptions. It never reads message content directly; the only message
 * data it sees is what Graph delivers in the ChangeNotification webhook, and
 * it forwards that data verbatim to Service Bus for other agents to consume.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { DefaultAzureCredential, TokenCredential } from '@azure/identity';
import { Client as GraphClient } from '@microsoft/microsoft-graph-client';
import { TokenCredentialAuthenticationProvider } from '@microsoft/microsoft-graph-client/authProviders/azureTokenCredentials/index.js';
import { ServiceBusClient } from '@azure/service-bus';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { runWithDeadline } from './boundedOperation.js';
import { createToolFailureResult } from './toolFailureResult.js';
import { notificationMessageId, webhookDeliveryStatus } from './webhookDelivery.js';
import { graphSigningReady, signGraphEnvelope } from './lickEnvelope.js';
import { v4 as uuidv4 } from 'uuid';

import {
  buildBusEnvelope,
  buildCreateChannelSubscriptionRequest,
  buildCreateMailSubscriptionRequest,
  buildRenewSubscriptionRequest,
  CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES,
  CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES,
  MAIL_SUBSCRIPTION_LIFETIME_MINUTES,
  MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES,
  classifyBatch,
  extractValidationToken,
  type ChangeNotificationBatch,
} from './subscriptions.js';


type StatefulMcpSession = {
  server: McpServer;
  transport: StreamableHTTPServerTransport;
};
// ---------------------------------------------------------------------------
// Structured logger
// ---------------------------------------------------------------------------

type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

function log(correlationId: string, severity: Severity, message: string, data?: unknown): void {
  process.stdout.write(
    JSON.stringify({
      timestamp: new Date().toISOString(),
      source: 'mcp-graph-server',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const TEAMS_TEAM_ID = process.env['TEAMS_TEAM_ID'];
const TEAMS_CHANNEL_ID = process.env['TEAMS_CHANNEL_ID'];
const SB_NAMESPACE_FQDN = process.env['SERVICE_BUS_NAMESPACE_FQDN'];
const GRAPH_NOTIFICATION_URL = process.env['GRAPH_NOTIFICATION_URL'];
const GRAPH_CLIENT_STATE_SECRET = process.env['GRAPH_CLIENT_STATE_SECRET'];
const OPS_MAILBOX_UPN = process.env['OPS_MAILBOX_UPN'];
const GRAPH_EVENTS_TOPIC = 'korenet-graph-events';
const BOT_PROXY_TIMEOUT_MS = 4000;
const TEAMS_POST_DEADLINE_MS = 8000;
// Bounds every remaining outbound Graph/Service-Bus call so a stalled request
// always settles and the tool returns a real error instead of hanging.
const GRAPH_REQUEST_DEADLINE_MS = Number(process.env['GRAPH_REQUEST_TIMEOUT_MS'] ?? '20000');
// Kept under Graph's ~10s webhook response window so we still return 202 in time.
const WEBHOOK_PUBLISH_DEADLINE_MS = Number(process.env['WEBHOOK_PUBLISH_TIMEOUT_MS'] ?? '5000');

// Observability/desktop mode (e.g. the Benjii Prime orchestrator spawns this
// server locally with KORENET_MCP_MODE=observability). In this mode the inbound
// Graph-webhook / subscription features are not used, so their pre-shared
// secrets are NOT required at startup — the read/outbound tools (e.g.
// msgraph_postTeamsMessage) still work. The subscription tools remain gated and
// will error clearly at call time if invoked without the secrets.
const OBSERVABILITY_MODE = process.env['KORENET_MCP_MODE'] === 'observability';

if (!TEAMS_TEAM_ID || !TEAMS_CHANNEL_ID) {
  log('startup', 'CRITICAL', 'TEAMS_TEAM_ID and TEAMS_CHANNEL_ID env vars are required');
  process.exit(1);
}
if (!SB_NAMESPACE_FQDN) {
  log(
    'startup',
    'CRITICAL',
    'SERVICE_BUS_NAMESPACE_FQDN env var is required (used to publish Graph webhook notifications to the korenet-graph-events topic)'
  );
  process.exit(1);
}
if (!OBSERVABILITY_MODE && !GRAPH_NOTIFICATION_URL) {
  log(
    'startup',
    'CRITICAL',
    'GRAPH_NOTIFICATION_URL env var is required (used as notificationUrl when creating Graph subscriptions; must be the externally-routable HTTPS URL of this server\u2019s /api/graph/notifications endpoint)'
  );
  process.exit(1);
}
if (!OBSERVABILITY_MODE && (!GRAPH_CLIENT_STATE_SECRET || GRAPH_CLIENT_STATE_SECRET.length < 16)) {
  log(
    'startup',
    'CRITICAL',
    'GRAPH_CLIENT_STATE_SECRET env var is required and must be \u226516 chars (pre-shared secret echoed back to us in every Graph webhook payload \u2014 used to authenticate the inbound webhook). Source from Azure Key Vault, never from a plaintext default.'
  );
  process.exit(1);
}

// ---------------------------------------------------------------------------
// Graph client (Workload Identity)
// ---------------------------------------------------------------------------

const credential: TokenCredential = new DefaultAzureCredential();

const authProvider = new TokenCredentialAuthenticationProvider(credential, {
  scopes: ['https://graph.microsoft.com/.default'],
});

const graphClient = GraphClient.initWithMiddleware({ authProvider });

// Service Bus client — used by the webhook endpoint to fan ChangeNotifications
// onto the `korenet-graph-events` topic, where they're consumed by agents via
// the eventbus MCP server's peek-lock receive tools (see Slice D).
const sbClient = new ServiceBusClient(SB_NAMESPACE_FQDN, credential);
const graphEventsSender = sbClient.createSender(GRAPH_EVENTS_TOPIC);

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// MCP tools: Graph subscription management
// ---------------------------------------------------------------------------
//
// All four tools delegate the request-body construction to subscriptions.ts so
// the validation logic (https-only, lifetime cap, clientState length, etc.) is
// exercised by unit tests without needing a live Graph client.

const SubscribeChannelInputSchema = z.object({
  teamId: z.string().min(1).describe('Microsoft Teams team ID (GUID).'),
  channelId: z.string().min(1).describe('Channel ID within the team (e.g. 19:...@thread.tacv2).'),
  changeType: z
    .enum(['created', 'updated', 'deleted', 'created,updated', 'created,updated,deleted'])
    .default('created,updated')
    .describe('Graph changeType to subscribe to.'),
  expirationMinutes: z
    .number()
    .int()
    .min(1)
    .max(CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES)
    .optional()
    .describe(`Subscription lifetime in minutes (max ${CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES}; default ${CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES}).`),
  correlationId: z.string().uuid().optional(),
});


// Graph subscription IDs are GUIDs. Enforce a UUID shape so the value can be
// safely interpolated into the `/subscriptions/{id}` Graph URL without
// path-traversal risk — mirrors the regex validation applied to teamId /
// channelId in subscriptions.ts.
const GraphSubscriptionIdSchema = z
  .string()
  .uuid('subscriptionId must be a GUID');

const SubscribeMailInputSchema = z.object({
  mailboxUpn: z
    .string()
    .email()
    .optional()
    .describe('Mailbox UPN to subscribe to (defaults to OPS_MAILBOX_UPN env var).'),
  changeType: z
    .enum(['created', 'updated', 'deleted', 'created,updated', 'created,updated,deleted'])
    .default('created')
    .describe('Graph changeType to subscribe to.'),
  expirationMinutes: z
    .number()
    .int()
    .min(1)
    .max(MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES)
    .optional()
    .describe(`Subscription lifetime in minutes (max ${MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES}; default ${MAIL_SUBSCRIPTION_LIFETIME_MINUTES}).`),
  correlationId: z.string().uuid().optional(),
});

const RenewInputSchema = z.object({
  subscriptionId: GraphSubscriptionIdSchema,
  resourceType: z
    .enum(['channel', 'mail'])
    .default('channel')
    .describe('Graph subscription resource type; channel/chat messages cap at 60 minutes, mail caps at 4230 minutes.'),
  expirationMinutes: z
    .number()
    .int()
    .min(1)
    .max(MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES)
    .optional(),
  correlationId: z.string().uuid().optional(),
});


const ListInputSchema = z.object({
  correlationId: z.string().uuid().optional(),
});


const DeleteInputSchema = z.object({
  subscriptionId: GraphSubscriptionIdSchema,
  correlationId: z.string().uuid().optional(),
});


// ---------------------------------------------------------------------------
// Health endpoints
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'mcp-graph-server',
    version: '1.1.1',
  });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'msgraph_postTeamsMessage',
    'Post a structured operational alert message to the configured KoreNet Teams channel.',
    {
      message: z.string().describe('Alert message body (plain text or Markdown)'),
      correlationId: z.string().uuid().optional().describe('Correlation ID for tracing'),
      severity: z
        .enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'])
        .default('MEDIUM')
        .describe('Alert severity level'),
      channelId: z
        .string()
        .optional()
        .describe('Override channel ID (defaults to TEAMS_CHANNEL_ID env var)'),
    },
    async ({ message, correlationId, severity, channelId }: { message: string; correlationId?: string; severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'; channelId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const targetChannel = channelId ?? TEAMS_CHANNEL_ID!;
      const cardPayload = {
        $schema: 'http://adaptivecards.io/schemas/adaptive-card.json',
        type: 'AdaptiveCard',
        version: '1.5',
        body: [
          {
            type: 'Container',
            style: 'emphasis',
            items: [
              {
                type: 'TextBlock',
                text: `⚡ KoreNet Alert — ${severity}`,
                weight: 'Bolder',
                size: 'Medium',
                color: severity === 'CRITICAL' ? 'Attention' : severity === 'HIGH' ? 'Warning' : 'Default',
              },
              {
                type: 'TextBlock',
                text: message,
                wrap: true,
              },
              {
                type: 'FactSet',
                facts: [
                  { title: 'Severity', value: severity },
                  { title: 'CorrelationId', value: corrId },
                  { title: 'Timestamp', value: new Date().toISOString() },
                  { title: 'Source', value: 'mcp-graph-server' },
                ],
              },
            ],
          },
        ],
      };
      const adaptiveCard = {
        body: {
          contentType: 'html',
          content: `<attachment id="adaptive-card-1"></attachment>`,
        },
        attachments: [
          {
            id: 'adaptive-card-1',
            contentType: 'application/vnd.microsoft.card.adaptive',
            content: JSON.stringify(cardPayload),
          },
        ],
      };

      try {
        // Graph channel messages POST does not support app-only context for
        // regular messages. However, it DOES support app-only with the 
        // Teamwork.Migrate.All permission when migration header is set.
        // For production two-way, use the Bot Framework proactive messaging.
        // Fallback: try direct Graph post (works with delegated token contexts
        // and in some beta app-only scenarios).
        const BOT_PROXY_URL = process.env['BOT_PROXY_URL'] || 'http://korenet-korenet-msteams.default.svc.cluster.local:8080';
        const proactivePayload = {
          channelId: targetChannel,
          teamId: TEAMS_TEAM_ID,
          adaptiveCard: cardPayload,
          text: `⚡ KoreNet Alert — ${severity}\n\n${message}\n\nCorrelationId: ${corrId} | ${new Date().toISOString()}`,
          correlationId: corrId,
          severity,
        };

        await runWithDeadline((async () => {
          const resp = await fetch(`${BOT_PROXY_URL}/api/proactive-message`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(proactivePayload),
            signal: AbortSignal.timeout(BOT_PROXY_TIMEOUT_MS),
          });

          if (!resp.ok) {
            // Fallback: try Graph API directly (may work in delegated contexts).
            const graphPayload = {
              body: {
                contentType: 'text',
                content: `⚡ KoreNet Alert — ${severity}\n\n${message}\n\nCorrelationId: ${corrId} | Source: mcp-graph-server | ${new Date().toISOString()}`,
              },
            };
            await graphClient
              .api(`/teams/${TEAMS_TEAM_ID}/channels/${targetChannel}/messages`)
              .post(graphPayload);
          }
        })(), TEAMS_POST_DEADLINE_MS, 'Teams post');

        log(corrId, severity, 'Teams message posted', { channelId: targetChannel });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId: corrId,
                channelId: targetChannel,
                severity,
                timestamp: new Date().toISOString(),
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `msgraph.postTeamsMessage failed: ${msg}`);
        return createToolFailureResult('msgraph.postTeamsMessage', corrId, { severity, channelId }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'msgraph_sendMail',
    'Send an email via Microsoft Graph from a configured KoreNet mailbox (app-only). Requires the Mail.Send application permission with admin consent (fleet gated-pack G1); fails closed until granted.',
    {
      to: z.array(z.string().email()).min(1).describe('Recipient email address(es).'),
      subject: z.string().min(1).describe('Email subject line.'),
      body: z.string().min(1).describe('Email body (plain text or HTML per bodyType).'),
      bodyType: z.enum(['Text', 'HTML']).default('Text').describe('Body content type.'),
      from: z.string().email().optional().describe('Sender mailbox UPN (defaults to OPS_MAILBOX_UPN env var).'),
      cc: z.array(z.string().email()).optional().describe('CC recipients.'),
      saveToSentItems: z.boolean().default(true).describe('Save a copy in the sender Sent Items.'),
      correlationId: z.string().uuid().optional().describe('Correlation ID for tracing.'),
    },
    async ({ to, subject, body, bodyType, from, cc, saveToSentItems, correlationId }: { to: string[]; subject: string; body: string; bodyType: 'Text' | 'HTML'; from?: string; cc?: string[]; saveToSentItems: boolean; correlationId?: string }) => {
      const corrId = correlationId ?? uuidv4();
      const sender = from ?? OPS_MAILBOX_UPN;
      if (!sender) {
        return createToolFailureResult('msgraph.sendMail', corrId, { recipientCount: to.length }, new Error("sender required (pass 'from' or set OPS_MAILBOX_UPN env var)"));
      }
      try {
        const mail = {
          message: {
            subject,
            body: { contentType: bodyType, content: body },
            toRecipients: to.map((a) => ({ emailAddress: { address: a } })),
            ...(cc && cc.length ? { ccRecipients: cc.map((a) => ({ emailAddress: { address: a } })) } : {}),
          },
          saveToSentItems,
        };
        await runWithDeadline(
          graphClient.api(`/users/${encodeURIComponent(sender)}/sendMail`).post(mail),
          GRAPH_REQUEST_DEADLINE_MS,
          'msgraph.sendMail',
        );
        log(corrId, 'LOW', 'Graph mail sent', { from: sender, recipients: to.length, subject });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId: corrId,
                from: sender,
                to,
                subject,
                timestamp: new Date().toISOString(),
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `msgraph.sendMail failed: ${msg}`);
        return createToolFailureResult('msgraph.sendMail', corrId, { sender, recipientCount: to.length }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'msgraph_subscribeToChannel',
    'Create a Microsoft Graph change-notification subscription for a Teams channel\u2019s messages. Notifications are delivered to this server\u2019s /api/graph/notifications endpoint and re-published to the korenet-graph-events Service Bus topic.',
    SubscribeChannelInputSchema.shape,
    async (input: z.infer<typeof SubscribeChannelInputSchema>) => {
      const corrId = input.correlationId ?? uuidv4();
      try {
        const body = buildCreateChannelSubscriptionRequest({
          teamId: input.teamId,
          channelId: input.channelId,
          notificationUrl: GRAPH_NOTIFICATION_URL!,
          clientState: GRAPH_CLIENT_STATE_SECRET!,
          expirationMinutes: input.expirationMinutes,
          changeType: input.changeType,
        });
        const created = await runWithDeadline(
          graphClient.api('/subscriptions').post(body),
          GRAPH_REQUEST_DEADLINE_MS,
          'msgraph.subscribeToChannel',
        );
        log(corrId, 'LOW', 'Graph subscription created', {
          subscriptionId: created.id,
          resource: body.resource,
          expirationDateTime: created.expirationDateTime,
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId: corrId,
                subscriptionId: created.id,
                expirationDateTime: created.expirationDateTime,
                resource: body.resource,
                changeType: body.changeType,
                notificationUrl: body.notificationUrl,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `msgraph.subscribeToChannel failed: ${msg}`);
        return createToolFailureResult('msgraph.subscribeToChannel', corrId, { teamId: input.teamId, channelId: input.channelId }, err);
      }
    }
  );


  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'msgraph_subscribeToOpsMailbox',
    'Create a Microsoft Graph change-notification subscription for the configured ops mailbox Inbox. Notifications are delivered to this server’s /api/graph/notifications endpoint and re-published to the korenet-graph-events Service Bus topic.',
    SubscribeMailInputSchema.shape,
    async (input: z.infer<typeof SubscribeMailInputSchema>) => {
      const corrId = input.correlationId ?? uuidv4();
      const mailboxUpn = input.mailboxUpn ?? OPS_MAILBOX_UPN;
      if (!mailboxUpn) {
        return createToolFailureResult('msgraph.subscribeToOpsMailbox', corrId, {}, new Error('OPS_MAILBOX_UPN env var is required when mailboxUpn is not provided'));
      }
      try {
        const body = buildCreateMailSubscriptionRequest({
          mailboxUpn,
          notificationUrl: GRAPH_NOTIFICATION_URL!,
          clientState: GRAPH_CLIENT_STATE_SECRET!,
          expirationMinutes: input.expirationMinutes,
          changeType: input.changeType,
        });
        const created = await runWithDeadline(
          graphClient.api('/subscriptions').post(body),
          GRAPH_REQUEST_DEADLINE_MS,
          'msgraph.subscribeToOpsMailbox',
        );
        log(corrId, 'LOW', 'Graph ops mailbox subscription created', {
          subscriptionId: created.id,
          resource: body.resource,
          expirationDateTime: created.expirationDateTime,
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId: corrId,
                subscriptionId: created.id,
                expirationDateTime: created.expirationDateTime,
                resource: body.resource,
                changeType: body.changeType,
                notificationUrl: body.notificationUrl,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `msgraph.subscribeToOpsMailbox failed: ${msg}`);
        return createToolFailureResult('msgraph.subscribeToOpsMailbox', corrId, { mailboxUpn }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'msgraph_renewSubscription',
    'Extend an existing Graph subscription\u2019s expirationDateTime. Set resourceType=mail for ops mailbox subscriptions so the 4230-minute mail lifetime cap is used instead of the 60-minute channel/chat cap.',
    RenewInputSchema.shape,
    async (input: z.infer<typeof RenewInputSchema>) => {
      const corrId = input.correlationId ?? uuidv4();
      try {
        const body = buildRenewSubscriptionRequest({
          expirationMinutes: input.expirationMinutes,
          resourceType: input.resourceType,
        });
        const renewed = await runWithDeadline(
          graphClient.api(`/subscriptions/${input.subscriptionId}`).patch(body),
          GRAPH_REQUEST_DEADLINE_MS,
          'msgraph.renewSubscription',
        );
        log(corrId, 'LOW', 'Graph subscription renewed', {
          subscriptionId: input.subscriptionId,
          expirationDateTime: renewed.expirationDateTime,
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId: corrId,
                subscriptionId: input.subscriptionId,
                resourceType: input.resourceType,
                expirationDateTime: renewed.expirationDateTime,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `msgraph.renewSubscription failed: ${msg}`);
        return createToolFailureResult('msgraph.renewSubscription', corrId, { subscriptionId: input.subscriptionId, resourceType: input.resourceType }, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'msgraph_listSubscriptions',
    'List the Graph subscriptions currently owned by this app registration. Useful for reconciling subscription state with what KoreNet expects to be active.',
    ListInputSchema.shape,
    async (input: z.infer<typeof ListInputSchema>) => {
      const corrId = input.correlationId ?? uuidv4();
      try {
        const list = await runWithDeadline(
          graphClient.api('/subscriptions').get(),
          GRAPH_REQUEST_DEADLINE_MS,
          'msgraph.listSubscriptions',
        );
        const subs = Array.isArray(list?.value) ? list.value : [];
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId: corrId,
                count: subs.length,
                // Strip clientState before returning — the secret never leaves the
                // server, even on the read side.
                subscriptions: subs.map((s: Record<string, unknown>) =>
                  Object.fromEntries(Object.entries(s).filter(([key]) => key !== 'clientState'))
                ),
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `msgraph.listSubscriptions failed: ${msg}`);
        return createToolFailureResult('msgraph.listSubscriptions', corrId, {}, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'msgraph_deleteSubscription',
    'Delete a Graph subscription by id. Use this to cleanly tear down a channel webhook when the corresponding KoreNet consumer is no longer active.',
    DeleteInputSchema.shape,
    async (input: z.infer<typeof DeleteInputSchema>) => {
      const corrId = input.correlationId ?? uuidv4();
      try {
        await runWithDeadline(
          graphClient.api(`/subscriptions/${input.subscriptionId}`).delete(),
          GRAPH_REQUEST_DEADLINE_MS,
          'msgraph.deleteSubscription',
        );
        log(corrId, 'LOW', 'Graph subscription deleted', { subscriptionId: input.subscriptionId });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                correlationId: corrId,
                subscriptionId: input.subscriptionId,
              }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `msgraph.deleteSubscription failed: ${msg}`);
        return createToolFailureResult('msgraph.deleteSubscription', corrId, { subscriptionId: input.subscriptionId }, err);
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
  res.status(200).json({ status: 'ok', service: 'mcp-graph-server', timestamp: new Date().toISOString() });
});

app.get('/readyz', (_req, res) => {
  if (!TEAMS_TEAM_ID || !TEAMS_CHANNEL_ID) {
    return res.status(503).json({ status: 'not ready', reason: 'Teams env vars not set' });
  }
  if (!SB_NAMESPACE_FQDN || !GRAPH_NOTIFICATION_URL || !GRAPH_CLIENT_STATE_SECRET) {
    return res
      .status(503)
      .json({ status: 'not ready', reason: 'Service Bus / webhook env vars not set' });
  }
  if (!OPS_MAILBOX_UPN) {
    return res.status(503).json({ status: 'not ready', reason: 'OPS_MAILBOX_UPN env var not set' });
  }
  if (!graphSigningReady(process.env['LICK__HmacKey'] ?? process.env['KORE_LICK_HMAC_KEY'])) {
    return res.status(503).json({ status: 'not ready', reason: 'Graph LICK signing configuration unavailable' });
  }
  return res.status(200).json({ status: 'ready', service: 'mcp-graph-server' });
});

// ---------------------------------------------------------------------------
// Inbound webhook endpoint: POST /api/graph/notifications
// ---------------------------------------------------------------------------
//
// Microsoft Graph delivers ChangeNotifications here. Two cases:
//   1. URL-validation challenge: Graph posts with ?validationToken=<token> and
//      expects a 200 OK with text/plain body containing the URL-decoded token
//      within 10 seconds. We respond synchronously.
//   2. Real notification batch: body is `{ value: ChangeNotification[] }`.
//      Each notification carries the `clientState` we set at subscription
//      time; mismatches are rejected (per-item) and logged at HIGH severity.
//      Accepted items are published to the `korenet-graph-events` Service
//      Bus topic verbatim (minus clientState).
//
// A failed publish returns 503 so Graph can redeliver the notification batch.

app.post(
  '/api/graph/notifications',
  // Graph uses application/json; allow up to 1 MB just in case batches are large.
  express.json({ limit: '1mb' }),
  async (req, res) => {
    const corrId = uuidv4();

    // 1) URL-validation challenge.
    const validationToken = extractValidationToken(req.query);
    if (validationToken !== null) {
      log(corrId, 'LOW', 'Graph webhook validation challenge received');
      res.status(200).type('text/plain').send(validationToken);
      return;
    }

    // 2) Notification batch.
    const batch = req.body as ChangeNotificationBatch | undefined;
    if (!batch || !Array.isArray(batch.value)) {
      log(corrId, 'HIGH', 'Graph webhook batch missing value[]');
      res.status(400).json({ error: 'missing value[]' });
      return;
    }

    const { accepted, rejected } = classifyBatch(batch, GRAPH_CLIENT_STATE_SECRET!);

    if (rejected.length > 0) {
      log(corrId, 'HIGH', `Graph webhook rejected ${rejected.length}/${batch.value.length} notification(s)`, {
        rejected,
      });
    }

    let published = 0;
    const publishErrors: Array<{ subscriptionId: string; error: string }> = [];
    for (const notification of accepted) {
      const envelope = buildBusEnvelope(notification, uuidv4());
      try {
        const signed = signGraphEnvelope(envelope,
          process.env['LICK__HmacKey'] ?? process.env['KORE_LICK_HMAC_KEY'],
          Math.floor(Date.now() / 1000));
        // Graph drops the webhook if we don't answer in ~10s, so bound the publish.
        await runWithDeadline(
          graphEventsSender.sendMessages({
            messageId: notificationMessageId(notification),
            body: envelope,
            contentType: 'application/json',
            correlationId: envelope.correlationId,
            subject: `graph.${envelope.changeType}`,
            applicationProperties: {
              ...signed.properties,
              correlationId: envelope.correlationId,
              source: envelope.source,
              topic: envelope.topic,
              changeType: envelope.changeType,
              subscriptionId: envelope.subscriptionId,
            },
          }),
          WEBHOOK_PUBLISH_DEADLINE_MS,
          'webhook.publishToGraphEvents',
        );
        published += 1;
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(corrId, 'CRITICAL', `Failed to publish Graph notification to ${GRAPH_EVENTS_TOPIC}: ${msg}`, {
          subscriptionId: notification.subscriptionId,
          resource: notification.resource,
        });
        publishErrors.push({ subscriptionId: notification.subscriptionId, error: msg });
      }
    }

    log(corrId, 'LOW', `Graph webhook batch processed`, {
      accepted: accepted.length,
      rejected: rejected.length,
      published,
      publishErrors: publishErrors.length,
    });

    res.status(webhookDeliveryStatus(publishErrors.length)).json({
      correlationId: corrId,
      accepted: accepted.length,
      rejected: rejected.length,
      published,
      publishErrors: publishErrors.length,
    });
  }
);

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
    log('startup', 'LOW', `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}; Graph webhook at POST /api/graph/notifications`);
  });

  const shutdown = async (signal: string): Promise<void> => {
    log('shutdown', 'LOW', `received ${signal}, closing Service Bus sender`);
    try {
      await graphEventsSender.close();
      await sbClient.close();
    } catch (err: unknown) {
      log('shutdown', 'MEDIUM', `error closing Service Bus client: ${err instanceof Error ? err.message : String(err)}`);
    }
    process.exit(0);
  };
  process.on('SIGINT', () => void shutdown('SIGINT'));
  process.on('SIGTERM', () => void shutdown('SIGTERM'));

  log('startup', 'LOW', 'mcp-graph-server started');
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
