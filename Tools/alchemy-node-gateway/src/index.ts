/**
 * alchemy-node-gateway — KoreNet's Ethereum JSON-RPC provider surface.
 *
 * Behaviour contract (fail-closed):
 *  - The upstream URL is assembled ONLY from env: ALCHEMY_UPSTREAM_URL (full
 *    URL incl. key path) or ALCHEMY_BASE_URL + ALCHEMY_API_KEY.
 *  - With no upstream configured, every JSON-RPC call returns a JSON-RPC
 *    error (-32001, "gateway_not_configured") with HTTP 503. There is no
 *    unauthenticated fallback route and no stubbed response.
 *  - The API key is never logged and never echoed into responses.
 *  - /health is a liveness surface (process up).
 *  - /ready probes the upstream with eth_chainId and reports 200 only when
 *    the upstream answered a valid chainId.
 *  - /status reports configured/chainId/blockNumber/syncing without secrets.
 */
import express, { Request, Response } from 'express';

const PORT = Number(process.env.PORT || 8080);
const UPSTREAM_URL = buildUpstreamUrl();
const UPSTREAM_TIMEOUT_MS = Number(process.env.UPSTREAM_TIMEOUT_MS || 15000);
const JSON_RPC_ERROR = { code: -32001, message: 'gateway_not_configured' };

function buildUpstreamUrl(): string | undefined {
  const full = process.env.ALCHEMY_UPSTREAM_URL?.trim();
  if (full) return full;
  const base = process.env.ALCHEMY_BASE_URL?.trim();
  const key = process.env.ALCHEMY_API_KEY?.trim();
  if (!base || !key) return undefined;
  return `${base.replace(/\/+$/, '')}/v2/${key}`;
}

async function callUpstream(method: string, params: unknown[] = []): Promise<unknown> {
  if (!UPSTREAM_URL) {
    throw new Error('no upstream configured');
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), UPSTREAM_TIMEOUT_MS);
  try {
    const res = await fetch(UPSTREAM_URL, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
      signal: controller.signal,
    });
    const body = (await res.json()) as { result?: unknown; error?: { code: number; message: string } };
    if (!res.ok || body.error) {
      throw new Error(body.error ? `upstream rpc error ${body.error.code}` : `upstream http ${res.status}`);
    }
    return body.result;
  } finally {
    clearTimeout(timer);
  }
}

const app = express();
app.use(express.json({ limit: '512kb' }));

app.get('/health', (_req: Request, res: Response) => {
  res.status(200).json({ status: 'up', service: 'alchemy-node-gateway', configured: Boolean(UPSTREAM_URL) });
});

app.get('/ready', async (_req: Request, res: Response) => {
  if (!UPSTREAM_URL) {
    res.status(503).json({ ready: false, reason: 'no_upstream_configured' });
    return;
  }
  try {
    const chainId = await callUpstream('eth_chainId');
    res.status(200).json({ ready: true, chainId });
  } catch (err) {
    res.status(503).json({ ready: false, reason: 'upstream_unreachable' });
  }
});

app.get('/status', async (_req: Request, res: Response) => {
  const base = { service: 'alchemy-node-gateway', configured: Boolean(UPSTREAM_URL) };
  if (!UPSTREAM_URL) {
    res.status(503).json({ ...base, status: 'FAIL_CLOSED', reason: 'no_upstream_configured' });
    return;
  }
  try {
    const [chainId, blockNumber, syncing] = await Promise.all([
      callUpstream('eth_chainId'),
      callUpstream('eth_blockNumber'),
      callUpstream('eth_syncing'),
    ]);
    res.status(200).json({ ...base, status: 'OK', chainId, blockNumber, syncing });
  } catch (err) {
    res.status(503).json({ ...base, status: 'UPSTREAM_UNREACHABLE' });
  }
});

app.post('/', async (req: Request, res: Response) => {
  if (!UPSTREAM_URL) {
    res.status(503).json({ jsonrpc: '2.0', id: req.body?.id ?? null, error: JSON_RPC_ERROR });
    return;
  }
  const { method, params, id } = req.body ?? {};
  if (typeof method !== 'string' || !method) {
    res.status(400).json({ jsonrpc: '2.0', id: id ?? null, error: { code: -32600, message: 'invalid request' } });
    return;
  }
  try {
    const result = await callUpstream(method, Array.isArray(params) ? params : []);
    res.status(200).json({ jsonrpc: '2.0', id: id ?? null, result });
  } catch (err) {
    const msg = err instanceof Error ? err.message : 'upstream_error';
    res.status(502).json({ jsonrpc: '2.0', id: id ?? null, error: { code: -32000, message: msg } });
  }
});

app.listen(PORT, () => {
  // Deliberately logs presence of configuration, never its value.
  console.log(JSON.stringify({
    event: 'alchemy_node_gateway_started',
    port: PORT,
    upstreamConfigured: Boolean(UPSTREAM_URL),
    upstreamHost: UPSTREAM_URL ? new URL(UPSTREAM_URL).host : null,
  }));
});
