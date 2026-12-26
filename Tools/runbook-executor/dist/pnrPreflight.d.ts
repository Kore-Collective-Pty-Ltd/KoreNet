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
export type PreflightDecision = {
    allowed: true;
    state: 'Armed';
    killSwitchArmed: false;
    rawStatus: PnrGoLiveStatusLike;
} | {
    allowed: false;
    reason: 'PNR_PREFLIGHT_DISABLED_BUT_UNSET' | 'PNR_GO_LIVE_NOT_ARMED' | 'PNR_KILL_SWITCH_ARMED' | 'PNR_PREFLIGHT_HTTP_ERROR' | 'PNR_PREFLIGHT_NETWORK_ERROR' | 'PNR_PREFLIGHT_MALFORMED_RESPONSE';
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
export declare function loadPreflightConfigFromEnv(env?: NodeJS.ProcessEnv): PreflightConfig;
export declare function evaluatePreflightResponse(raw: unknown): PreflightDecision;
export declare function checkPnrPreflight(config?: PreflightConfig): Promise<PreflightDecision>;
//# sourceMappingURL=pnrPreflight.d.ts.map