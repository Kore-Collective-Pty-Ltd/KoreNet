export declare const DEFAULT_LIVENESS_PORT = 8081;
/** Slack added to a runbook's own timeout before the sentinel calls it wedged. */
export declare const BUSY_GRACE_MS = 60000;
/** Missed heartbeats tolerated while idle, before the sentinel reports unhealthy. */
export declare const IDLE_GRACE_MS = 60000;
export type LivenessSentinel = {
    markBusy(runbookId: string, timeoutMs: number): void;
    markIdle(): void;
    stop(): Promise<void>;
};
export declare function livenessWorkerPath(): string;
export declare function startLivenessSentinel(port?: number, idleGraceMs?: number): LivenessSentinel;
//# sourceMappingURL=livenessSentinel.d.ts.map