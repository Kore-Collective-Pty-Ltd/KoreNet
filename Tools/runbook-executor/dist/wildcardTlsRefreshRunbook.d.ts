export declare const WILDCARD_TLS_REFRESH_RUNBOOK_ID = "RB-WILDCARD-TLS-REFRESH-001";
export type WildcardTlsRefreshResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function validateWildcardTlsRefreshParameters(runbookId: string, parameters: Record<string, unknown>): string | undefined;
export declare function dispatchWildcardTlsRefreshRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>): Promise<WildcardTlsRefreshResult>;
//# sourceMappingURL=wildcardTlsRefreshRunbook.d.ts.map