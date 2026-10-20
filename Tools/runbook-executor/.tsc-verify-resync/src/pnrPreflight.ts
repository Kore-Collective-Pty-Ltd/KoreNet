/**
 * PNR preflight gate (Slice E).
 *
 * Before runbook-executor authorizes any state-changing runbook, it asks the
 * KoreOps.PNR.Module control plane for the current GO-LIVE / kill-switch
 * state. If the bus has surfaced enough CRITICAL errors that the kill-switch
 * is armed, or if GO-LIVE has never been armed, every runbook execution must
 * be refused — including the ones that would otherwise pass the confirmation
 * phrase check.
 *
 * Fail-CLOSED behaviour:
 * - If PNR is unreachable (network error, non-2xx, malformed body), refuse.
 * - If `PNR_PREFLIGHT_URL` is unset, refuse, unless `PNR_PREFLIGHT_DISABLED`
 *   is explicitly set to "true" (only for local dev / unit tests).
 *
 * The shape returned by the upstream `/api/v1/pnr/go-live/status` endpoint is
 * the `PnrGoLiveStatus` C# record. We tolerate camelCase and PascalCase keys
 * because System.Text.Json defaults differ across module configurations.
 */
export type PreflightDecision =
  | { allowed: true; state: 'Armed'; killSwitchArmed: false; rawStatus: PnrGoLiveStatusLike }
  | {
      allowed: false;
      reason:
        | 'PNR_PREFLIGHT_DISABLED_BUT_UNSET'
        | 'PNR_GO_LIVE_NOT_ARMED'
        | 'PNR_KILL_SWITCH_ARMED'
        | 'PNR_PREFLIGHT_HTTP_ERROR'
        | 'PNR_PREFLIGHT_NETWORK_ERROR'
        | 'PNR_PREFLIGHT_MALFORMED_RESPONSE';
      detail: string;
      rawStatus?: PnrGoLiveStatusLike;
    };

export interface PnrGoLiveStatusLike {
  state?: string | number;
  State?: string | number;
  killSwitchArmed?: boolean;
  KillSwitchArmed?: boolean;
  armedAtUtc?: string | null;
  ArmedAtUtc?: string | null;
  armedBy?: string | null;
  ArmedBy?: string | null;
  killSwitchArmedAtUtc?: string | null;
  KillSwitchArmedAtUtc?: string | null;
  authoritativeTopics?: string[];
  AuthoritativeTopics?: string[];
}

export interface PreflightConfig {
  /** Base URL of the PNR module, e.g. https://pnr.internal.korenet/, no trailing path. */
  pnrPreflightUrl?: string;
  /** Optional bearer token for the PNR sentinel auth filter. */
  pnrPreflightToken?: string;
  /**
   * Escape hatch for local dev / unit tests. When `true`, preflight is skipped
   * entirely and the runbook is allowed. NEVER set this in production.
   */
  pnrPreflightDisabled?: boolean;
  /** Override the global fetch (test seam). */
  fetchImpl?: typeof fetch;
  /** Override the GO-LIVE status path. */
  statusPath?: string;
  /** Override timeout in milliseconds. Defaults to 3000. */
  timeoutMs?: number;
}

const DEFAULT_STATUS_PATH = '/api/v1/pnr/go-live/status';
const DEFAULT_TIMEOUT_MS = 3000;

export function loadPreflightConfigFromEnv(env: NodeJS.ProcessEnv = process.env): PreflightConfig {
  return {
    pnrPreflightUrl: env['PNR_PREFLIGHT_URL'],
    pnrPreflightToken: env['PNR_PREFLIGHT_TOKEN'],
    pnrPreflightDisabled: env['PNR_PREFLIGHT_DISABLED'] === 'true',
    statusPath: env['PNR_PREFLIGHT_STATUS_PATH'] ?? DEFAULT_STATUS_PATH,
    timeoutMs: env['PNR_PREFLIGHT_TIMEOUT_MS']
      ? Math.max(100, parseInt(env['PNR_PREFLIGHT_TIMEOUT_MS'] ?? '', 10) || DEFAULT_TIMEOUT_MS)
      : DEFAULT_TIMEOUT_MS,
  };
}

function pickStateField(raw: PnrGoLiveStatusLike): string | undefined {
  const state = raw.state ?? raw.State;
  if (typeof state === 'string') return state;
  if (state === 0) return 'NotArmed';
  if (state === 1) return 'Armed';
  if (state === 2) return 'Revoked';
  return undefined;
}

function pickKillSwitchArmedField(raw: PnrGoLiveStatusLike): boolean | undefined {
  if (typeof raw.killSwitchArmed === 'boolean') return raw.killSwitchArmed;
  if (typeof raw.KillSwitchArmed === 'boolean') return raw.KillSwitchArmed;
  return undefined;
}

export function evaluatePreflightResponse(raw: unknown): PreflightDecision {
  if (raw === null || typeof raw !== 'object') {
    return {
      allowed: false,
      reason: 'PNR_PREFLIGHT_MALFORMED_RESPONSE',
      detail: 'PNR status response was not a JSON object',
    };
  }

  const status = raw as PnrGoLiveStatusLike;
  const stateField = pickStateField(status);
  const killSwitchField = pickKillSwitchArmedField(status);

  if (typeof stateField !== 'string' || typeof killSwitchField !== 'boolean') {
    return {
      allowed: false,
      reason: 'PNR_PREFLIGHT_MALFORMED_RESPONSE',
      detail: `PNR status response missing state/killSwitchArmed (state=${stateField}, killSwitchArmed=${killSwitchField})`,
      rawStatus: status,
    };
  }

  if (killSwitchField === true) {
    return {
      allowed: false,
      reason: 'PNR_KILL_SWITCH_ARMED',
      detail: 'PNR kill-switch is ARMED — all runbook execution halted',
      rawStatus: status,
    };
  }

  if (stateField !== 'Armed') {
    return {
      allowed: false,
      reason: 'PNR_GO_LIVE_NOT_ARMED',
      detail: `PNR GO-LIVE state is "${stateField}", expected "Armed"`,
      rawStatus: status,
    };
  }

  return { allowed: true, state: 'Armed', killSwitchArmed: false, rawStatus: status };
}

export async function checkPnrPreflight(config: PreflightConfig = loadPreflightConfigFromEnv()): Promise<PreflightDecision> {
  if (config.pnrPreflightDisabled === true) {
    // Explicit local-dev opt-out. Caller logs this loudly.
    return { allowed: true, state: 'Armed', killSwitchArmed: false, rawStatus: {} };
  }

  if (!config.pnrPreflightUrl) {
    // Fail-CLOSED: if neither URL nor explicit disable is set, refuse rather
    // than silently letting runbooks through with no preflight wiring.
    return {
      allowed: false,
      reason: 'PNR_PREFLIGHT_DISABLED_BUT_UNSET',
      detail: 'PNR_PREFLIGHT_URL is not set and PNR_PREFLIGHT_DISABLED is not "true"; refusing fail-closed',
    };
  }

  const base = config.pnrPreflightUrl.replace(/\/+$/, '');
  const path = config.statusPath ?? DEFAULT_STATUS_PATH;
  const url = `${base}${path.startsWith('/') ? path : `/${path}`}`;

  const fetchImpl = config.fetchImpl ?? globalThis.fetch;
  if (typeof fetchImpl !== 'function') {
    return {
      allowed: false,
      reason: 'PNR_PREFLIGHT_NETWORK_ERROR',
      detail: 'No fetch implementation available in this runtime',
    };
  }

  const controller = new AbortController();
  const timeoutHandle = setTimeout(() => controller.abort(), config.timeoutMs ?? DEFAULT_TIMEOUT_MS);

  try {
    const headers: Record<string, string> = { accept: 'application/json' };
    if (config.pnrPreflightToken) {
      headers['authorization'] = `Bearer ${config.pnrPreflightToken}`;
    }

    const res = await fetchImpl(url, { method: 'GET', headers, signal: controller.signal });
    if (!res.ok) {
      return {
        allowed: false,
        reason: 'PNR_PREFLIGHT_HTTP_ERROR',
        detail: `PNR preflight HTTP ${res.status} from ${url}`,
      };
    }

    let body: unknown;
    try {
      body = await res.json();
    } catch (err: unknown) {
      return {
        allowed: false,
        reason: 'PNR_PREFLIGHT_MALFORMED_RESPONSE',
        detail: `PNR preflight returned non-JSON body: ${err instanceof Error ? err.message : String(err)}`,
      };
    }

    return evaluatePreflightResponse(body);
  } catch (err: unknown) {
    const timeoutMs = config.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    // An AbortController timeout surfaces as a generic "This operation was aborted"
    // message, which tells the operator nothing. Detect the timeout case explicitly
    // and emit an actionable detail (target URL, timeout, remediation) instead.
    const isTimeout =
      controller.signal.aborted ||
      (err instanceof Error && (err.name === 'AbortError' || /abort/i.test(err.message)));
    const detail = isTimeout
      ? `PNR preflight timed out after ${timeoutMs}ms contacting ${url} — no response received. ` +
        `Gate treated as CLOSED (fail-safe). Verify PNR_PREFLIGHT_URL is reachable from the executor ` +
        `(e.g. in-cluster http://koreops-pnr.korenet.svc), or raise PNR_PREFLIGHT_TIMEOUT_MS.`
      : `PNR preflight fetch to ${url} failed: ${err instanceof Error ? err.message : String(err)}`;
    return {
      allowed: false,
      reason: 'PNR_PREFLIGHT_NETWORK_ERROR',
      detail,
    };
  } finally {
    clearTimeout(timeoutHandle);
  }
}
