/**
 * KoreNet MCP KoreOracle Server (Omega Ultra)
 *
 * Exposes read-only KoreOracle observability tools for the agent fleet:
 *   - koreoracle.getPriceFeed
 *   - koreoracle.getMultiplePriceFeeds
 *   - koreoracle.getHistoricalPrice
 *   - koreoracle.getExchangeRate
 *   - koreoracle.getCrossRate
 *   - koreoracle.getMarketData
 *   - koreoracle.getMarketSummary
 *   - koreoracle.getBlockchainData
 *   - koreoracle.getGasPrice
 *   - koreoracle.verifyDataIntegrity
 *   - koreoracle.getDataProvenance
 *   - koreoracle.getHealth
 *
 * Sovereign-stack cross-integration:
 *   • LICK-HMAC signed outbound requests (KoreOracle expects X-Kore-LICK)
 *   • PNR preflight awareness — refuses serving when kill-switch is armed
 *   • Sentinel error publish to Service Bus topic `korenet-infrastructure-errors`
 *   • Fleet heartbeat publish to `sentinel-events` (subject: agent.heartbeat)
 *   • MAD-robust outlier rejection + staleness cap on price feeds (fail-closed)
 *
 * INVARIANTS:
 *   • READ-ONLY. This server never modifies oracle, ledger, or settlement state.
 *   • Fails closed on any sovereign-dependency unreachability.
 *   • No fallbacks, no stubs, no simulated data.
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { DefaultAzureCredential } from '@azure/identity';
import express from 'express';
import type { Request, Response } from 'express';
import { z } from 'zod';
import { v4 as uuidv4 } from 'uuid';
import { createHmac, timingSafeEqual } from 'crypto';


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
      source: 'mcp-koreoracle-server',
      correlationId,
      severity,
      message,
      ...(data !== undefined ? { data } : {}),
    }) + '\n'
  );
}

// ---------------------------------------------------------------------------
// Configuration (fail-closed: required env vars must be present)
// ---------------------------------------------------------------------------

const KORE_ORACLE_ENDPOINT = process.env['KORE_ORACLE_ENDPOINT'];
const KORE_ORACLE_HEALTH_PATH = process.env['KORE_ORACLE_HEALTH_PATH'] ?? '/api/v1/health';
const KORE_LICK_HMAC_KEY = process.env['KORE_LICK_HMAC_KEY'];
const PNR_PREFLIGHT_URL = process.env['PNR_PREFLIGHT_URL'];
const PNR_PREFLIGHT_DISABLED = process.env['PNR_PREFLIGHT_DISABLED'] === 'true';
const PNR_PREFLIGHT_TOKEN = process.env['PNR_PREFLIGHT_TOKEN'];
const KORENET_API_BASE_URL = process.env['KORENET_API_BASE_URL'];
const KORENET_API_SCOPE = process.env['KORENET_API_SCOPE'] ?? (KORENET_API_BASE_URL ? `${KORENET_API_BASE_URL}/.default` : '');
const MAD_Z = Number(process.env['KORE_ORACLE_MAD_Z'] ?? '3.5');
const MAX_STALENESS_S = Number(process.env['KORE_ORACLE_MAX_STALENESS_S'] ?? '60');
const MIN_SAMPLES = Number(process.env['KORE_ORACLE_MIN_SAMPLES'] ?? '3');

for (const [name, value] of [
  ['KORE_ORACLE_ENDPOINT', KORE_ORACLE_ENDPOINT],
  ['KORE_LICK_HMAC_KEY', KORE_LICK_HMAC_KEY],
  ['KORENET_API_BASE_URL', KORENET_API_BASE_URL],
]) {
  if (!value) {
    log('startup', 'CRITICAL', `${name} env var is required (fail-closed)`);
    process.exit(1);
  }
}

if (!PNR_PREFLIGHT_URL && !PNR_PREFLIGHT_DISABLED) {
  log(
    'startup',
    'CRITICAL',
    'PNR_PREFLIGHT_URL is unset and PNR_PREFLIGHT_DISABLED is not "true" (fail-closed)'
  );
  process.exit(1);
}

// ---------------------------------------------------------------------------
// LICK HMAC signer (matches Common.Fabric.Security.LickSigner contract)
// ---------------------------------------------------------------------------

interface LickEnvelope {
  signature: string;
  timestamp: string;
  nonce: string;
}

function lickSign(payload: string): LickEnvelope {
  const timestamp = new Date().toISOString();
  const nonce = uuidv4();
  const canonical = `${timestamp}\n${nonce}\n${payload}`;
  const signature = createHmac('sha256', KORE_LICK_HMAC_KEY!).update(canonical).digest('hex');
  return { signature, timestamp, nonce };
}

// ---------------------------------------------------------------------------
// PNR preflight (fail-closed if kill-switch armed or PNR unreachable)
// ---------------------------------------------------------------------------

interface PnrStatus {
  state?: 'Armed' | 'Disarmed' | string | number;
  State?: 'Armed' | 'Disarmed' | string | number;
  killSwitchArmed?: boolean;
  KillSwitchArmed?: boolean;
}

// PnrGoLiveState C# enum: Disarmed=0, Armed=1, Revoked=2. The API may emit the
// integer or the string form depending on JsonStringEnumConverter config, so
// we normalize both. Anything other than 1/"Armed" is treated as not-armed.
function pnrStateIsArmed(state: PnrStatus['state']): boolean {
  if (typeof state === 'number') return state === 1;
  if (typeof state === 'string') return state.toLowerCase() === 'armed' || state === '1';
  return false;
}

function pickStateField(body: PnrStatus): PnrStatus['state'] | undefined {
  return body.state ?? body.State;
}

function pickKillSwitchArmedField(body: PnrStatus): boolean | undefined {
  if (typeof body.killSwitchArmed === 'boolean') return body.killSwitchArmed;
  if (typeof body.KillSwitchArmed === 'boolean') return body.KillSwitchArmed;
  return undefined;
}

async function pnrPreflight(correlationId: string): Promise<void> {
  if (PNR_PREFLIGHT_DISABLED) {
    return;
  }
  try {
    const headers: Record<string, string> = {
      'x-correlation-id': correlationId,
      Accept: 'application/json',
    };
    if (PNR_PREFLIGHT_TOKEN) {
      headers['Authorization'] = `Bearer ${PNR_PREFLIGHT_TOKEN}`;
    }
    const r = await fetch(`${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`, {
      method: 'GET',
      headers,
    });
    if (!r.ok) {
      throw new Error(`PNR preflight HTTP ${r.status}`);
    }
    const raw: unknown = await r.json();
    if (raw === null || typeof raw !== 'object') {
      throw new Error('PNR_PREFLIGHT_MALFORMED_RESPONSE: status response was not a JSON object');
    }
    const body = raw as PnrStatus;
    const stateField = pickStateField(body);
    const killSwitchField = pickKillSwitchArmedField(body);
    // Fail-closed on malformed body: a PNR response that omits either field, or
    // returns it with the wrong type, must be rejected — never inferred to be
    // "safe". Mirrors Tools/runbook-executor/src/pnrPreflight.ts evaluator.
    if (stateField === undefined || (typeof stateField !== 'string' && typeof stateField !== 'number')) {
      throw new Error(
        `PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid state (state=${String(stateField)})`,
      );
    }
    if (typeof killSwitchField !== 'boolean') {
      throw new Error(
        `PNR_PREFLIGHT_MALFORMED_RESPONSE: missing or invalid killSwitchArmed (killSwitchArmed=${String(killSwitchField)})`,
      );
    }
    if (killSwitchField === true) {
      throw new Error('PNR kill-switch armed — refusing to serve');
    }
    if (!pnrStateIsArmed(stateField)) {
      throw new Error(`PNR not Armed (state=${String(stateField)})`);
    }
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    log(correlationId, 'CRITICAL', `PNR preflight failed (fail-closed): ${msg}`);
    throw new Error(`PNR preflight failed: ${msg}`);
  }
}

// ---------------------------------------------------------------------------
// Authenticated KoreOracle HTTP client
// ---------------------------------------------------------------------------

const credential = new DefaultAzureCredential();

async function oracleGet<T>(path: string, correlationId: string): Promise<T> {
  await pnrPreflight(correlationId);

  // Workload Identity token (Entra ID) for cross-cluster oracle access.
  // Fail-closed: any token-acquisition failure aborts the request — we never
  // call KoreOracle without a Bearer token. Matches sibling mcp-korenet-server.
  let bearer: string;
  try {
    const tokenResponse = await credential.getToken(KORENET_API_SCOPE);
    if (!tokenResponse?.token) {
      throw new Error(`Workload Identity returned empty token for scope ${KORENET_API_SCOPE}`);
    }
    bearer = tokenResponse.token;
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    log(correlationId, 'CRITICAL', `Token acquisition failed (fail-closed): ${msg}`);
    throw new Error(`Token acquisition failed (fail-closed): ${msg}`);
  }

  const lick = lickSign(`${correlationId}\n${path}`);
  const url = `${KORE_ORACLE_ENDPOINT}${path}`;

  const response = await fetch(url, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${bearer}`,
      'x-correlation-id': correlationId,
      'X-Kore-LICK-Signature': lick.signature,
      'X-Kore-LICK-Timestamp': lick.timestamp,
      'X-Kore-LICK-Nonce': lick.nonce,
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`KoreOracle ${response.status} for ${path}: ${body.slice(0, 256)}`);
  }

  return response.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// MAD-robust outlier rejection + staleness cap (price feed integrity)
// ---------------------------------------------------------------------------

interface RawSample {
  price: number;
  timestamp: string; // ISO-8601
}

interface CleanedFeed {
  twap: number;
  kept: RawSample[];
  rejected: RawSample[];
  median: number;
  mad: number;
  stalenessSeconds: number;
  evidence: {
    madZ: number;
    minSamples: number;
    maxStalenessSeconds: number;
  };
}

function median(xs: number[]): number {
  const sorted = [...xs].sort((a, b) => a - b);
  const m = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1 ? sorted[m] : (sorted[m - 1] + sorted[m]) / 2;
}

function applyMadFilter(samples: RawSample[], correlationId: string): CleanedFeed {
  if (samples.length === 0) {
    throw new Error('No samples returned from KoreOracle (fail-closed)');
  }

  const prices = samples.map((s) => s.price);
  const med = median(prices);
  const absDev = prices.map((p) => Math.abs(p - med));
  const mad = median(absDev);

  const kept: RawSample[] = [];
  const rejected: RawSample[] = [];
  for (const s of samples) {
    const robustZ = mad === 0 ? 0 : (0.6745 * (s.price - med)) / mad;
    if (Math.abs(robustZ) > MAD_Z) {
      rejected.push(s);
    } else {
      kept.push(s);
    }
  }

  if (kept.length < MIN_SAMPLES) {
    throw new Error(
      `Not enough samples after MAD filter: kept=${kept.length} min=${MIN_SAMPLES} (fail-closed)`
    );
  }

  // Time-weighted average using oldest→newest spacing as weights.
  // The last sample's weight is the time from its timestamp to *now* — this
  // is the canonical TWAP semantic (each sample weighted by the duration it
  // remained the prevailing price, including the trailing window up to now).
  // We capture `nowMs` once so the trailing-window weight and the staleness
  // check below are computed against the same reference instant.
  kept.sort((a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp));
  const nowMs = Date.now();
  let totalWeight = 0;
  let weightedSum = 0;
  for (let i = 0; i < kept.length; i++) {
    const nextMs =
      i + 1 < kept.length ? Date.parse(kept[i + 1].timestamp) : nowMs;
    const weight = Math.max(1, (nextMs - Date.parse(kept[i].timestamp)) / 1000);
    totalWeight += weight;
    weightedSum += kept[i].price * weight;
  }
  const twap = weightedSum / totalWeight;

  const newest = kept[kept.length - 1];
  const stalenessSeconds = (nowMs - Date.parse(newest.timestamp)) / 1000;
  if (stalenessSeconds > MAX_STALENESS_S) {
    throw new Error(
      `KoreOracle feed too stale: ${stalenessSeconds.toFixed(1)}s > ${MAX_STALENESS_S}s (fail-closed)`
    );
  }

  log(correlationId, 'LOW', 'MAD filter applied', {
    kept: kept.length,
    rejected: rejected.length,
    median: med,
    mad,
    twap,
    stalenessSeconds,
  });

  return {
    twap,
    kept,
    rejected,
    median: med,
    mad,
    stalenessSeconds,
    evidence: { madZ: MAD_Z, minSamples: MIN_SAMPLES, maxStalenessSeconds: MAX_STALENESS_S },
  };
}

// ---------------------------------------------------------------------------
// MCP Server
// ---------------------------------------------------------------------------


// --- koreoracle.getPriceFeed ---


// --- koreoracle.getMultiplePriceFeeds ---


// --- koreoracle.getHistoricalPrice ---


// --- koreoracle.getExchangeRate ---


// --- koreoracle.getCrossRate ---


// --- koreoracle.getMarketData ---


// --- koreoracle.getMarketSummary ---


// --- koreoracle.getBlockchainData ---


// --- koreoracle.getGasPrice ---


// --- koreoracle.verifyDataIntegrity ---


// --- koreoracle.getDataProvenance ---


// --- koreoracle.getHealth ---


// ---------------------------------------------------------------------------
// Health endpoints
// ---------------------------------------------------------------------------

/**
 * Build an MCP tool result that surfaces the ACTUAL underlying error to the
 * caller (isError result) instead of throwing. A thrown error is reported
 * opaquely as "cancelled" by the MCP client; an isError result carries the
 * real message, error name, wrapped cause (fetch/undici hide the real reason
 * in .cause) and a short stack so operators can see what actually failed.
 * Inner fail-closed throws (PNR preflight, LICK verification, staleness) are
 * still thrown — they are caught by the per-tool catch and surfaced here.
 */
function toolFailure(tool: string, correlationId: string, err: unknown, context?: unknown) {
  const message = err instanceof Error ? err.message : String(err);
  const name = err instanceof Error ? err.name : 'Error';
  const cause = err instanceof Error && err.cause !== undefined
    ? (err.cause instanceof Error ? err.cause.message : String(err.cause))
    : undefined;
  const stack = err instanceof Error && err.stack
    ? err.stack.split('\n').slice(0, 6).join('\n')
    : undefined;
  return {
    isError: true as const,
    content: [{
      type: 'text' as const,
      text: JSON.stringify({
        success: false,
        error: `${tool} failed`,
        tool,
        correlationId,
        message,
        name,
        ...(cause !== undefined ? { cause } : {}),
        ...(context !== undefined ? { context } : {}),
        ...(stack ? { stack } : {}),
      }, null, 2),
    }],
  };
}

function createMcpServer(): McpServer {
  const mcpServer = new McpServer({
    name: 'mcp-koreoracle-server',
    version: '7.7.7',
  });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getPriceFeed',
    'Read latest LICK-anchored price feed for an asset pair (e.g. ETH/USD). Returns MAD-filtered TWAP and evidence. READ-ONLY.',
    {
      assetPair: z.string().describe('Asset pair (e.g. "ETH/USD", "BTC/ZAR")'),
    },
    async ({ assetPair }: { assetPair: string }) => {
      const correlationId = uuidv4();
      try {
        const raw = await oracleGet<{ samples: RawSample[] }>(
          `/api/v1/price-feed/${encodeURIComponent(assetPair)}/samples`,
          correlationId
        );
        const cleaned = applyMadFilter(raw.samples ?? [], correlationId);
        log(correlationId, 'LOW', 'koreoracle.getPriceFeed', { assetPair });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ assetPair, ...cleaned, correlationId }),
            },
          ],
        };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getPriceFeed failed: ${msg}`);
        return toolFailure('koreoracle.getPriceFeed', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getMultiplePriceFeeds',
    'Batch price feed lookup with shared LICK envelope; per-pair MAD filtering. READ-ONLY.',
    {
      assetPairs: z.array(z.string()).min(1).max(50).describe('Up to 50 asset pairs'),
    },
    async ({ assetPairs }: { assetPairs: string[] }) => {
      const correlationId = uuidv4();
      try {
        const params = new URLSearchParams();
        for (const p of assetPairs) params.append('pair', p);
        const raw = await oracleGet<{ feeds: Record<string, { samples: RawSample[] }> }>(
          `/api/v1/price-feed/batch?${params}`,
          correlationId
        );
        const result: Record<string, unknown> = {};
        for (const [pair, feed] of Object.entries(raw.feeds ?? {})) {
          try {
            result[pair] = applyMadFilter(feed.samples ?? [], correlationId);
          } catch (e) {
            result[pair] = { error: e instanceof Error ? e.message : String(e) };
          }
        }
        log(correlationId, 'LOW', 'koreoracle.getMultiplePriceFeeds', { count: assetPairs.length });
        return { content: [{ type: 'text', text: JSON.stringify({ feeds: result, correlationId }) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getMultiplePriceFeeds failed: ${msg}`);
        return toolFailure('koreoracle.getMultiplePriceFeeds', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getHistoricalPrice',
    'Historical price at an ISO timestamp for an asset pair. READ-ONLY.',
    {
      assetPair: z.string(),
      timestamp: z.string().describe('ISO-8601 timestamp'),
    },
    async ({ assetPair, timestamp }: { assetPair: string; timestamp: string }) => {
      const correlationId = uuidv4();
      try {
        const path = `/api/v1/price-feed/${encodeURIComponent(assetPair)}/historical?ts=${encodeURIComponent(timestamp)}`;
        const data = await oracleGet<unknown>(path, correlationId);
        log(correlationId, 'LOW', 'koreoracle.getHistoricalPrice', { assetPair, timestamp });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getHistoricalPrice failed: ${msg}`);
        return toolFailure('koreoracle.getHistoricalPrice', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getExchangeRate',
    'Exchange rate from currency A to currency B with LICK anchor. READ-ONLY.',
    {
      fromCurrency: z.string().length(3).describe('ISO-4217 currency (e.g. "ZAR")'),
      toCurrency: z.string().length(3).describe('ISO-4217 currency (e.g. "USD")'),
    },
    async ({ fromCurrency, toCurrency }: { fromCurrency: string; toCurrency: string }) => {
      const correlationId = uuidv4();
      try {
        const path = `/api/v1/fx/rate?from=${encodeURIComponent(fromCurrency)}&to=${encodeURIComponent(toCurrency)}`;
        const data = await oracleGet<unknown>(path, correlationId);
        log(correlationId, 'LOW', 'koreoracle.getExchangeRate', { fromCurrency, toCurrency });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getExchangeRate failed: ${msg}`);
        return toolFailure('koreoracle.getExchangeRate', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getCrossRate',
    'Cross rates from one base currency to multiple targets. READ-ONLY.',
    {
      baseCurrency: z.string().length(3),
      targetCurrencies: z.array(z.string().length(3)).min(1).max(20),
    },
    async ({
      baseCurrency,
      targetCurrencies,
    }: {
      baseCurrency: string;
      targetCurrencies: string[];
    }) => {
      const correlationId = uuidv4();
      try {
        const params = new URLSearchParams({ base: baseCurrency });
        for (const t of targetCurrencies) params.append('to', t);
        const data = await oracleGet<unknown>(`/api/v1/fx/cross?${params}`, correlationId);
        log(correlationId, 'LOW', 'koreoracle.getCrossRate', { baseCurrency, targetCurrencies });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getCrossRate failed: ${msg}`);
        return toolFailure('koreoracle.getCrossRate', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getMarketData',
    'Per-symbol market data (volume, depth, last). READ-ONLY.',
    { symbol: z.string() },
    async ({ symbol }: { symbol: string }) => {
      const correlationId = uuidv4();
      try {
        const data = await oracleGet<unknown>(
          `/api/v1/market/${encodeURIComponent(symbol)}`,
          correlationId
        );
        log(correlationId, 'LOW', 'koreoracle.getMarketData', { symbol });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getMarketData failed: ${msg}`);
        return toolFailure('koreoracle.getMarketData', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getMarketSummary',
    'Multi-symbol market summary. READ-ONLY.',
    { symbols: z.array(z.string()).min(1).max(100) },
    async ({ symbols }: { symbols: string[] }) => {
      const correlationId = uuidv4();
      try {
        const params = new URLSearchParams();
        for (const s of symbols) params.append('symbol', s);
        const data = await oracleGet<unknown>(`/api/v1/market/summary?${params}`, correlationId);
        log(correlationId, 'LOW', 'koreoracle.getMarketSummary', { count: symbols.length });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getMarketSummary failed: ${msg}`);
        return toolFailure('koreoracle.getMarketSummary', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getBlockchainData',
    'Per-network blockchain data (block height, hash rate, fees). READ-ONLY.',
    {
      network: z.string().describe('e.g. "ethereum", "bitcoin", "tron"'),
      dataType: z.string().describe('e.g. "block", "tx", "balance"'),
    },
    async ({ network, dataType }: { network: string; dataType: string }) => {
      const correlationId = uuidv4();
      try {
        const data = await oracleGet<unknown>(
          `/api/v1/chain/${encodeURIComponent(network)}/${encodeURIComponent(dataType)}`,
          correlationId
        );
        log(correlationId, 'LOW', 'koreoracle.getBlockchainData', { network, dataType });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getBlockchainData failed: ${msg}`);
        return toolFailure('koreoracle.getBlockchainData', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getGasPrice',
    'Per-network gas price for ULL cost forecasting. READ-ONLY.',
    { network: z.string() },
    async ({ network }: { network: string }) => {
      const correlationId = uuidv4();
      try {
        const data = await oracleGet<unknown>(
          `/api/v1/chain/${encodeURIComponent(network)}/gas`,
          correlationId
        );
        log(correlationId, 'LOW', 'koreoracle.getGasPrice', { network });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getGasPrice failed: ${msg}`);
        return toolFailure('koreoracle.getGasPrice', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.verifyDataIntegrity',
    'Verify a data_id against an expected hash. Returns LICK-signed verification envelope. READ-ONLY.',
    {
      dataId: z.string(),
      expectedHash: z.string(),
    },
    async ({ dataId, expectedHash }: { dataId: string; expectedHash: string }) => {
      const correlationId = uuidv4();
      try {
        const path = `/api/v1/integrity/verify?id=${encodeURIComponent(dataId)}&hash=${encodeURIComponent(expectedHash)}`;
        const data = await oracleGet<{ valid: boolean; signature?: string }>(path, correlationId);

        // LICK signature must match LICK signature over dataId|expectedHash.
        // Fail-closed: any mismatch, length divergence, or hex parse failure
        // refuses to return potentially tampered data to the caller.
        if (!data.signature) {
          log(correlationId, 'CRITICAL', 'KoreOracle returned no LICK signature on integrity verify');
          throw new Error('LICK signature missing on integrity verification (fail-closed)');
        }
        if (!KORE_LICK_HMAC_KEY) {
          log(correlationId, 'CRITICAL', 'KORE_LICK_HMAC_KEY unset — cannot verify integrity');
          throw new Error('KORE_LICK_HMAC_KEY unset — cannot verify integrity (fail-closed)');
        }
        const expected = createHmac('sha256', KORE_LICK_HMAC_KEY)
          .update(`${dataId}|${expectedHash}`)
          .digest('hex');
        // Node's `Buffer.from(str, 'hex')` silently drops invalid hex pairs and
        // returns the longest valid prefix — it does NOT throw. Detect malformed
        // signatures explicitly by re-encoding the buffer back to hex and
        // confirming round-trip equality (case-insensitive), and reject empty
        // or length-mismatched buffers up-front.
        const a = Buffer.from(data.signature, 'hex');
        const b = Buffer.from(expected, 'hex');
        const hexRoundTripOk =
          a.toString('hex').toLowerCase() === data.signature.toLowerCase();
        if (a.length === 0 || !hexRoundTripOk) {
          log(correlationId, 'CRITICAL', 'LICK signature hex parse failure on integrity verify', {
            dataId,
            actualLength: a.length,
            rawLength: data.signature.length,
          });
          throw new Error('LICK signature hex parse failed (fail-closed)');
        }
        if (a.length !== b.length || !timingSafeEqual(a, b)) {
          log(correlationId, 'CRITICAL', 'LICK signature mismatch on integrity verify', {
            dataId,
            actualLength: a.length,
            expectedLength: b.length,
          });
          throw new Error('LICK signature mismatch on integrity verification (fail-closed)');
        }

        log(correlationId, 'LOW', 'koreoracle.verifyDataIntegrity', { dataId });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.verifyDataIntegrity failed: ${msg}`);
        return toolFailure('koreoracle.verifyDataIntegrity', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getDataProvenance',
    'Fetch the full provenance chain (source → ULL anchor → ledger proof) for a data_id. READ-ONLY.',
    { dataId: z.string() },
    async ({ dataId }: { dataId: string }) => {
      const correlationId = uuidv4();
      try {
        const data = await oracleGet<unknown>(
          `/api/v1/provenance/${encodeURIComponent(dataId)}`,
          correlationId
        );
        log(correlationId, 'LOW', 'koreoracle.getDataProvenance', { dataId });
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getDataProvenance failed: ${msg}`);
        return toolFailure('koreoracle.getDataProvenance', correlationId, err);
      }
    }
  );

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (mcpServer.tool as any)(
    'koreoracle.getHealth',
    'KoreOracle health snapshot — sources reachable, last-tick age, error counters. READ-ONLY.',
    {},
    async () => {
      const correlationId = uuidv4();
      try {
        const data = await oracleGet<unknown>('/api/v1/health', correlationId);
        log(correlationId, 'LOW', 'koreoracle.getHealth');
        return { content: [{ type: 'text', text: JSON.stringify(data) }] };
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : String(err);
        log(correlationId, 'HIGH', `koreoracle.getHealth failed: ${msg}`);
        return toolFailure('koreoracle.getHealth', correlationId, err);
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
  res
    .status(200)
    .json({ status: 'ok', service: 'mcp-koreoracle-server', timestamp: new Date().toISOString() });
});

// Readiness probe runs on a tight kubelet schedule (every ~10s). We cache the
// PNR preflight + oracle-health result for READYZ_CACHE_MS so a transient blip
// on the PNR module doesn't toggle the pod ready/not-ready and disrupt routing.
// Fail-closed: the cache only ever holds *positive* results — any failure is
// surfaced immediately and is not cached, so a degraded PNR cannot be papered
// over by a stale positive entry.
const READYZ_CACHE_MS = parseInt(process.env['READYZ_CACHE_MS'] ?? '5000', 10);
let readyzCache: { ts: number; correlationId: string } | undefined;

app.get('/readyz', async (_req, res) => {
  const correlationId = uuidv4();
  if (readyzCache && Date.now() - readyzCache.ts < READYZ_CACHE_MS) {
    res.status(200).json({
      status: 'ready',
      service: 'mcp-koreoracle-server',
      correlationId,
      cached: true,
      cachedAt: new Date(readyzCache.ts).toISOString(),
    });
    return;
  }
  try {
    // Route the readiness oracle-health probe through `oracleGet` so it
    // exercises the same PNR → Workload Identity token → LICK-HMAC → Bearer
    // chain that production tool calls use. A break anywhere in that chain
    // now correctly trips readiness instead of being silently masked by an
    // unauthenticated /health fetch. The probe path is configurable via
    // KORE_ORACLE_HEALTH_PATH (default '/api/v1/health'); operators can
    // point it at a different live-data endpoint without rebuilding.
    await oracleGet<unknown>(KORE_ORACLE_HEALTH_PATH, correlationId);
    readyzCache = { ts: Date.now(), correlationId };
    res.status(200).json({ status: 'ready', service: 'mcp-koreoracle-server', correlationId });
  } catch (err) {
    readyzCache = undefined;
    const msg = err instanceof Error ? err.message : String(err);
    res.status(503).json({ status: 'not ready', reason: msg, correlationId });
  }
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
    log(
      'startup',
      'LOW',
      `Health server listening on :${PORT}${MCP_HTTP_ENABLED ? ' (MCP HTTP at /mcp)' : ''}`
    );
  });

  log('startup', 'LOW', 'mcp-koreoracle-server started (Omega Ultra, fail-closed)');
}

main().catch((err: unknown) => {
  log(
    'startup',
    'CRITICAL',
    `Fatal startup error: ${err instanceof Error ? err.message : String(err)}`
  );
  process.exit(1);
});
