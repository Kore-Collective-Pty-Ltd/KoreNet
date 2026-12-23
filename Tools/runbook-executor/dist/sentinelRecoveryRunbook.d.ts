export declare const SENTINEL_RECOVERY_RUNBOOK_ID = "RB-SENTINEL-RECOVERY-001";
export declare const SENTINEL_RECOVERY_TARGETS: {
    readonly 'korenet-akskoreneet-sentinel-ledger-finality': {
        readonly container: "sentinel-ledger-finality";
        readonly repository: "sentinel-ledger-finality";
    };
    readonly 'korenet-akskoreneet-sentinel-persona': {
        readonly container: "sentinel-persona";
        readonly repository: "sentinel-persona";
    };
    readonly 'korenet-akskoreneet-sentinel-worker': {
        readonly container: "sentinel-worker";
        readonly repository: "korenet/sentinel-worker";
    };
    readonly 'sentinel-chat': {
        readonly container: "sentinel-chat";
        readonly repository: "korenet/sentinel-chat";
    };
    readonly sentinelcli: {
        readonly container: "sentinelcli";
        readonly repository: "sentinelcli";
    };
};
export type SentinelCommand = (args: string[], stdin?: string) => {
    status: number | null;
    stdout: string;
    stderr: string;
};
export type SentinelRecoveryPorts = {
    kubectl: SentinelCommand;
    authenticate: (kubectl: SentinelCommand) => Promise<void>;
};
export type SentinelRecoveryResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function sentinelSpecSha256(value: unknown): string;
export declare function authenticateSentinelCredentials(kubectl: SentinelCommand): Promise<void>;
export declare function dispatchSentinelRecoveryRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports?: SentinelRecoveryPorts): Promise<SentinelRecoveryResult>;
//# sourceMappingURL=sentinelRecoveryRunbook.d.ts.map