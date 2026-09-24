import { readFileSync } from 'node:fs';
import { request } from 'node:https';
import { isIPv4 } from 'node:net';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { z } from 'zod';

const ORIGIN = 'https://mcp-genesis.korenet.cloud';
const POD_PORT = 8080;
export type GenesisFetch = typeof fetch;
export type GenesisPodEndpoint = { name: string; ip: string };

// The live mcp-genesis ingress terminates TLS with a publicly trusted
// wildcard certificate and declares no auth-tls (client certificate)
// requirement, so the edge probe authenticates the SERVER only: TLS 1.3,
// strict chain verification, and an optional operator-supplied CA pin.
// Client credentials are honoured only when BOTH halves are supplied so a
// half-configured identity can never fall back to anonymous silently.
export function genesisEdgeFetch(): GenesisFetch {
  const certFile = process.env['GENESIS_ROLLOUT_CLIENT_CERT_FILE'];
  const keyFile = process.env['GENESIS_ROLLOUT_CLIENT_KEY_FILE'];
  const caFile = process.env['GENESIS_ROLLOUT_CA_FILE'];
  if (Boolean(certFile) !== Boolean(keyFile)) throw new Error('Genesis rollout client certificate and key must be supplied together');
  const credentials = {
    ...(certFile && keyFile ? { cert: readFileSync(certFile), key: readFileSync(keyFile) } : {}),
    ...(caFile ? { ca: readFileSync(caFile) } : {}),
  };
  return async (input, init) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.origin !== ORIGIN || !['/readyz', '/mcp'].includes(url.pathname) || url.search || url.username || url.password) {
      throw new Error('Genesis probe URL is fixed');
    }
    const headers = new Headers(init?.headers);
    if (headers.has('cookie')) throw new Error('Genesis probe must not retain cookies');
    return new Promise<Response>((resolve, reject) => {
      const pending = request(url, {
        ...credentials, minVersion: 'TLSv1.3', rejectUnauthorized: true,
        method: init?.method ?? 'GET', headers: Object.fromEntries(headers),
        signal: init?.signal ?? undefined,
      }, response => {
        const chunks: Buffer[] = [];
        let bytes = 0;
        response.on('data', (chunk: Buffer) => {
          bytes += chunk.length;
          if (bytes > 1024 * 1024) pending.destroy(new Error('Genesis probe response exceeded limit'));
          else chunks.push(chunk);
        });
        response.on('error', reject);
        response.on('end', () => {
          const responseHeaders = new Headers();
          for (const [name, value] of Object.entries(response.headers)) {
            if (value !== undefined) responseHeaders.set(name, Array.isArray(value) ? value.join(', ') : value);
          }
          const status = response.statusCode ?? 500;
          resolve(new Response([204, 205, 304].includes(status) ? null : Buffer.concat(chunks), { status, headers: responseHeaders }));
        });
      });
      const timer = setTimeout(() => pending.destroy(new Error('Genesis probe timed out')), 20_000);
      pending.once('close', () => clearTimeout(timer));
      pending.once('error', reject);
      if (init?.body !== undefined && init.body !== null) {
        if (typeof init.body !== 'string') { pending.destroy(new Error('Unexpected Genesis probe request body')); return; }
        pending.write(init.body);
      }
      pending.end();
    });
  };
}

export async function verifyGenesisReadiness(http: GenesisFetch): Promise<void> {
  const response = await http(`${ORIGIN}/readyz`, { signal: AbortSignal.timeout(20_000) });
  if (response.status !== 200) throw new Error('Genesis readiness request failed');
  const body = await response.json() as Record<string, unknown>;
  if (body['status'] !== 'ready' || body['service'] !== 'mcp-genesis-server') throw new Error('Genesis readiness identity mismatch');
}

export async function verifyGenesisProtocol(http: GenesisFetch, correlationId: string, origin = ORIGIN): Promise<void> {
  const client = new Client({ name: 'genesis-rollout-verifier', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(new URL(`${origin}/mcp`), {
    fetch: async (url, options) => {
      const headers = new Headers(options?.headers);
      if (headers.has('cookie') || headers.has('mcp-session-id')) throw new Error('Genesis probe attempted session reuse');
      headers.set('x-correlation-id', correlationId);
      const response = await http(url, { ...options, headers });
      if (response.headers.has('mcp-session-id')) throw new Error('Genesis still requires a pod-local session');
      if (options?.method === 'POST' && response.status === 200
        && !response.headers.get('content-type')?.startsWith('application/json')) throw new Error('Genesis POST must return finite JSON');
      return response;
    },
  });
  try {
    await client.connect(transport, { timeout: 20_000 });
    const catalog = await client.listTools({}, { timeout: 20_000 });
    if (!['genesis_getRoot', 'genesis_verifyChain'].every(name => catalog.tools.some(tool => tool.name === name))) throw new Error('Genesis read tools missing');
    let totalAnchors = 0;
    for (const name of ['genesis_getRoot', 'genesis_verifyChain']) {
      const result = await client.callTool({ name, arguments: name === 'genesis_verifyChain'
        ? { correlationId, fromHeight: 0, maxBlocks: 100000 } : { correlationId } }, undefined, { timeout: 20_000 });
      const content = result.content as Array<{ type: string; text?: string }>;
      if (result.isError || content[0]?.type !== 'text' || !content[0].text) throw new Error('Genesis read tool failed');
      const body = JSON.parse(content[0].text) as Record<string, unknown>;
      if (body['correlationId'] !== correlationId) throw new Error('Genesis correlation mismatch');
      if (name === 'genesis_getRoot') {
        const anchor = z.object({ block_height: z.union([z.string().regex(/^[0-9]+$/), z.number().int().nonnegative()]), content_hash: z.string().regex(/^[a-f0-9]{64}$/) });
        const root = anchor.parse(body['root']);
        const head = anchor.parse(body['head']);
        totalAnchors = Number(body['totalAnchors']);
        if (!Number.isSafeInteger(totalAnchors) || totalAnchors < 1 || totalAnchors > 100000
          || Number(root.block_height) !== 0 || Number(head.block_height) !== totalAnchors - 1) throw new Error('Genesis root evidence missing or exceeds verification bound');
      }
      if (name === 'genesis_verifyChain' && (body['valid'] !== true || body['verifiedBlocks'] !== totalAnchors)) throw new Error('Genesis chain verification failed or incomplete');
    }
    for (const method of ['GET', 'DELETE']) {
      const response = await http(`${origin}/mcp`, { method, signal: AbortSignal.timeout(20_000) });
      if (response.status !== 405 || response.headers.get('allow') !== 'POST') throw new Error('Genesis transport method contract mismatch');
    }
  } finally {
    await client.close();
  }
}

// Pod addresses come from the API server's status.podIP for pods whose
// ReplicaSet ownership was already resolved to the target Deployment. Only
// routable unicast IPv4 addresses are accepted; anything that could redirect
// the probe to the executor itself or off-cluster is rejected.
export function isRoutableGenesisPodIp(ip: string): boolean {
  if (!isIPv4(ip)) return false;
  const [a, b] = ip.split('.').map(Number) as [number, number, number, number];
  return a !== 0 && a !== 127 && !(a === 169 && b === 254) && a < 224;
}

// Verifies each owned replica individually over the cluster network. The
// executor runs in-cluster with no egress policy between korenet-copilot pods,
// so pods are addressed directly on their container port; this needs no
// pods/portforward grant and no kubectl child process. Per-replica checking is
// what proves the stateless transport on EVERY pod, not just the one the
// ingress happened to route to.
export async function verifyGenesisOwnedPods(pods: GenesisPodEndpoint[], correlationId: string): Promise<void> {
  if (!pods.length || pods.some(pod => !/^mcp-genesis-[a-z0-9-]+$/.test(pod.name) || !isRoutableGenesisPodIp(pod.ip))
    || new Set(pods.map(pod => pod.ip)).size !== pods.length) {
    throw new Error('Invalid Genesis owned pod endpoint');
  }
  for (const pod of pods) {
    const origin = `http://${pod.ip}:${POD_PORT}`;
    const podFetch: GenesisFetch = (url, init) => {
      if (new URL(String(url)).origin !== origin) throw new Error('Genesis pod origin mismatch');
      return fetch(url, { ...init, redirect: 'error', signal: AbortSignal.any([
        ...(init?.signal ? [init.signal] : []), AbortSignal.timeout(20_000),
      ]) });
    };
    await verifyGenesisProtocol(podFetch, correlationId, origin);
  }
}
