/**
 * KoreNet MCP Graph Server
 *
 * Exposes msgraph.postTeamsMessage tool for posting operational alerts
 * to Microsoft Teams channels via Microsoft Graph API.
 *
 * Authentication: Workload Identity (DefaultAzureCredential) using
 * application permissions: ChannelMessage.Send (requires admin consent).
 *
 * INVARIANT: This server only POSTS messages. It cannot read messages,
 * access mail, or perform any other Graph operation.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { DefaultAzureCredential, TokenCredential } from '@azure/identity';
import { Client as GraphClient } from '@microsoft/microsoft-graph-client';
import { TokenCredentialAuthenticationProvider } from '@microsoft/microsoft-graph-client/authProviders/azureTokenCredentials/index.js';
import express from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';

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

if (!TEAMS_TEAM_ID || !TEAMS_CHANNEL_ID) {
  log('startup', 'CRITICAL', 'TEAMS_TEAM_ID and TEAMS_CHANNEL_ID env vars are required');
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

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------

const server = new McpServer({
  name: 'mcp-graph-server',
  version: '1.0.0',
});

const SeverityColors: Record<string, string> = {
  LOW: '#6CB33F',
  MEDIUM: '#F4AC45',
  HIGH: '#E05A2B',
  CRITICAL: '#D13438',
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
(server.tool as any)(
  'msgraph.postTeamsMessage',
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
    const color = SeverityColors[severity] ?? '#6CB33F';

    const adaptiveCard = {
      type: 'message',
      attachments: [
        {
          contentType: 'application/vnd.microsoft.card.adaptive',
          content: {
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
          },
        },
      ],
    };

    try {
      await graphClient
        .api(`/teams/${TEAMS_TEAM_ID}/channels/${targetChannel}/messages`)
        .post(adaptiveCard);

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
      throw new Error(`msgraph.postTeamsMessage [correlationId=${corrId}]: ${msg}`);
    }
  }
);

// ---------------------------------------------------------------------------
// Health endpoints
// ---------------------------------------------------------------------------

const app = express();
const PORT = parseInt(process.env['HEALTH_PORT'] ?? '8080', 10);

app.get('/healthz', (_req, res) => {
  res.status(200).json({ status: 'ok', service: 'mcp-graph-server', timestamp: new Date().toISOString() });
});

app.get('/readyz', (_req, res) => {
  if (!TEAMS_TEAM_ID || !TEAMS_CHANNEL_ID) {
    return res.status(503).json({ status: 'not ready', reason: 'Teams env vars not set' });
  }
  return res.status(200).json({ status: 'ready', service: 'mcp-graph-server' });
});

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const MCP_HTTP_ENABLED = process.env['MCP_HTTP_ENABLED'] === 'true';

  if (MCP_HTTP_ENABLED) {
    app.use(express.json());
    app.post('/mcp', async (req, res) => {
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4() });
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
    });
    app.get('/mcp', async (req, res) => {
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4() });
      await server.connect(transport);
      await transport.handleRequest(req, res);
    });
    app.delete('/mcp', async (req, res) => {
      const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => uuidv4() });
      await server.connect(transport);
      await transport.handleRequest(req, res);
    });
  } else {
    const transport = new StdioServerTransport();
    await server.connect(transport);
  }

  app.listen(PORT, () => {
    log('startup', 'LOW', `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}`);
  });

  log('startup', 'LOW', 'mcp-graph-server started');
}

main().catch((err: unknown) => {
  log('startup', 'CRITICAL', `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});
