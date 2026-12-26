"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.loadPreflightConfigFromEnv = loadPreflightConfigFromEnv;
exports.evaluatePreflightResponse = evaluatePreflightResponse;
exports.checkPnrPreflight = checkPnrPreflight;
const DEFAULT_STATUS_PATH = '/api/v1/pnr/go-live/status';
const DEFAULT_TIMEOUT_MS = 3000;
function loadPreflightConfigFromEnv(env = process.env) {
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
function pickStateField(raw) {
    const state = raw.state ?? raw.State;
    if (typeof state === 'string')
        return state;
    if (state === 0)
        return 'NotArmed';
    if (state === 1)
        return 'Armed';
    if (state === 2)
        return 'Revoked';
    return undefined;
}
function pickKillSwitchArmedField(raw) {
    if (typeof raw.killSwitchArmed === 'boolean')
        return raw.killSwitchArmed;
    if (typeof raw.KillSwitchArmed === 'boolean')
        return raw.KillSwitchArmed;
    return undefined;
}
function evaluatePreflightResponse(raw) {
    if (raw === null || typeof raw !== 'object') {
        return {
            allowed: false,
            reason: 'PNR_PREFLIGHT_MALFORMED_RESPONSE',
            detail: 'PNR status response was not a JSON object',
        };
    }
    const status = raw;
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
async function checkPnrPreflight(config = loadPreflightConfigFromEnv()) {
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
        const headers = { accept: 'application/json' };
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
        let body;
        try {
            body = await res.json();
        }
        catch (err) {
            return {
                allowed: false,
                reason: 'PNR_PREFLIGHT_MALFORMED_RESPONSE',
                detail: `PNR preflight returned non-JSON body: ${err instanceof Error ? err.message : String(err)}`,
            };
        }
        return evaluatePreflightResponse(body);
    }
    catch (err) {
        const timeoutMs = config.timeoutMs ?? DEFAULT_TIMEOUT_MS;
        // An AbortController timeout surfaces as a generic "This operation was aborted"
        // message, which tells the operator nothing. Detect the timeout case explicitly
        // and emit an actionable detail (target URL, timeout, remediation) instead.
        const isTimeout = controller.signal.aborted ||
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
    }
    finally {
        clearTimeout(timeoutHandle);
    }
}
//# sourceMappingURL=pnrPreflight.js.map