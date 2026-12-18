/**
 * KoreNet Omega 20 â€” Data Residency & Sovereignty Intelligence MCP server.
 *
 * READ-ONLY over the residency-intelligence service. Exposes:
 *   - res_getReport : pull + score the upstream residency snapshot.
 *   - res_analyze   : score a caller-supplied set of data assets.
 *   - res_score     : score a single data asset.
 *
 * This server NEVER migrates data, blocks a flow, or attaches a policy. The
 * downstream service only PROPOSES gated runbooks; execution runs through the
 * runbook-executor after a human confirmation phrase + PNR preflight.
 */
import { createHmac, randomUUID } from 'node:crypto';
import express from 'express';
import { z } from 'zod';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { createToolFailureResult } from './toolFailureResult.js';

const SERVICE_NAME = 'mcp-residency-intelligence-server';
const RES_API_BASE_URL = (
  process.env.RES_API_BASE_URL ||
  'http://omega20-residency-intelligence.default.svc.cluster.local'
).replace(/\/+$/, '');
const ERROR_TOPIC = process.env.RES_ERROR_TOPIC || 'korenet-infrastructure-errors';
const HTTP_PORT = Number.parseInt(process.env.MCP_HTTP_PORT || '8080', 10);
const REQUEST_TIMEOUT_MS = Number.parseInt(process.env.RES_TIMEOUT_MS || '15000', 10);

const RES_BEARER = process.env['RES_API_BEARER'];
const RES_JWT_SECRET = process.env['KORENET_JWT_SECRET'];
const RES_JWT_ISSUER = process.env['KORENET_JWT_ISSUER'] ?? 'korenet.cloud';
const RES_JWT_AUDIENCE = process.env['KORENET_JWT_AUDIENCE'] ?? 'api.korenet.cloud';
const RES_JWT_SUBJECT = process.env['KORENET_JWT_SUBJECT'] ?? 'mcp-residency-intelligence';

function base64Url(input: string | Buffer): string {
  return Buffer.from(input).toString('base64url');
}

function mintKorenetJwt(secret: string): string {
  const now = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({ sub: RES_JWT_SUBJECT, iss: RES_JWT_ISSUER, aud: RES_JWT_AUDIENCE, role: 'observer', iat: now, nbf: now, exp: now + 300 }),
  );
  const signature = createHmac('sha256', secret).update(`${header}.${payload}`).digest('base64url');
  return `${header}.${payload}.${signature}`;
}

function getBearerToken(): string | undefined {
  if (RES_BEARER) return RES_BEARER;
  if (RES_JWT_SECRET) return mintKorenetJwt(RES_JWT_SECRET);
  return undefined;
}

const dataAssetSchema = z.object({
  name: z.string().min(1),
  namespace: z.string().default('default'),
  classification: z.string().default('PUBLIC'),
  regionOfRecord: z.string().default(''),
  actualRegions: z.array(z.string()).default([]),
  allowedRegions: z.array(z.string()).default([]),
  crossBorderFlows: z.array(z.string()).default([]),
  residencyPolicy: z.string().nullish(),
});

type JsonRecord = Record<string, unknown>;

function log(level: string, event: string, fields: JsonRecord): void {
  process.stdout.write(
    `${JSON.stringify({
      timestamp: new Date().toISOString(),
      level,
      service: SERVICE_NAME,
      event,
      ...fields,
    })}\n`,
  );
}

async function callService(
  method: 'GET' | 'POST',
  path: string,
  correlationId: string,
  body?: unknown,
): Promise<JsonRecord> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const bearer = getBearerToken();
    const resp = await fetch(`${RES_API_BASE_URL}${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        'X-Correlation-Id': correlationId,
        ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    const text = await resp.text();
    let parsed: unknown = {};
    try {
      parsed = text ? JSON.parse(text) : {};
    } catch {
      parsed = { raw: text };
    }
    if (!resp.ok) {
      const err = new Error(
        `residency service ${method} ${path} returned ${resp.status}`,
      ) as Error & { status?: number; cause?: unknown };
      err.status = resp.status;
      err.cause = parsed;
      throw err;
    }
    return parsed as JsonRecord;
  } finally {
    clearTimeout(timer);
  }
}

function okResult(operation: string, correlationId: string, payload: JsonRecord) {
  return {
    content: [
      {
        type: 'text' as const,
        text: JSON.stringify({
          success: true,
          status: 'OK',
          operation,
          correlationId,
          ...payload,
        }),
      },
    ],
  };
}

function buildServer(): McpServer {
  const server = new McpServer({ name: SERVICE_NAME, version: '1.0.0' });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (server.tool as any)(
    'res_getReport',
    'Pull the upstream data-residency snapshot and return a LICK-signed sovereignty report (read-only).',
    { correlationId: z.string().optional() },
    async ({ correlationId }: { correlationId?: string }) => {
      const cid = correlationId || randomUUID();
      try {
        const report = await callService('GET', '/api/v1/residency/report', cid);
        return okResult('res_getReport', cid, { report });
      } catch (error) {
        log('error', 'res_getReport_failed', {
          correlationId: cid,
          errorTopic: ERROR_TOPIC,
          message: (error as Error).message,
        });
        return createToolFailureResult('res_getReport', cid, {}, error);
      }
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (server.tool as any)(
    'res_analyze',
    'Score a caller-supplied residency snapshot (data assets) and return a LICK-signed report with propose-only runbooks.',
    { assets: z.array(dataAssetSchema).min(1), correlationId: z.string().optional() },
    async ({ assets, correlationId }: { assets: unknown[]; correlationId?: string }) => {
      const cid = correlationId || randomUUID();
      try {
        const report = await callService('POST', '/api/v1/residency/analyze', cid, {
          assets,
        });
        return okResult('res_analyze', cid, { report });
      } catch (error) {
        log('error', 'res_analyze_failed', {
          correlationId: cid,
          errorTopic: ERROR_TOPIC,
          message: (error as Error).message,
        });
        return createToolFailureResult('res_analyze', cid, { assetCount: assets.length }, error);
      }
    },
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (server.tool as any)(
    'res_score',
    'Score a single data asset and return its LICK-signed sovereignty result (read-only).',
    { asset: dataAssetSchema, correlationId: z.string().optional() },
    async ({ asset, correlationId }: { asset: { name: string }; correlationId?: string }) => {
      const cid = correlationId || randomUUID();
      try {
        const report = await callService('POST', '/api/v1/residency/score', cid, asset);
        return okResult('res_score', cid, { report });
      } catch (error) {
        log('error', 'res_score_failed', {
          correlationId: cid,
          errorTopic: ERROR_TOPIC,
          message: (error as Error).message,
        });
        return createToolFailureResult('res_score', cid, { asset: asset.name }, error);
      }
    },
  );

  return server;
}

async function main(): Promise<void> {
  const mode = (process.env.MCP_TRANSPORT || 'http').toLowerCase();

  if (mode === 'stdio') {
    const server = buildServer();
    const transport = new StdioServerTransport();
    await server.connect(transport);
    log('info', 'server_started', { transport: 'stdio' });
    return;
  }

  const app = express();
  app.use(express.json({ limit: '2mb' }));

  app.get('/health', (_req, res) => {
    res.json({ status: 'ok', service: SERVICE_NAME });
  });
  app.get('/readyz', (_req, res) => {
    res.json({ status: 'ready', service: SERVICE_NAME, upstream: RES_API_BASE_URL });
  });

  app.post('/mcp', async (req, res) => {
    const server = buildServer();
    const transport = new StreamableHTTPServerTransport({
      sessionIdGenerator: undefined,
    });
    res.on('close', () => {
      void transport.close();
      void server.close();
    });
    try {
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
    } catch (error) {
      log('error', 'mcp_request_failed', { message: (error as Error).message });
      if (!res.headersSent) {
        res.status(500).json({ error: 'internal_error' });
      }
    }
  });

  app.listen(HTTP_PORT, () => {
    log('info', 'server_started', {
      transport: 'http',
      port: HTTP_PORT,
      upstream: RES_API_BASE_URL,
    });
  });
}

main().catch((error) => {
  log('fatal', 'server_crashed', { message: (error as Error).message });
  process.exit(1);
});
