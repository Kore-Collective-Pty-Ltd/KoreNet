export declare const API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID = "RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001";
export type ApiConnectivityDiagnostic = {
    eventType: 'executor.api.connectivity.diagnosed';
    source: 'runbook-executor';
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    target: string;
    status: 'PASS' | 'FAIL';
    dns: 'NOT_OBSERVED' | 'RESOLVED' | 'FAILED';
    tcpConnected: boolean;
    httpStatus: number | null;
    errorCode: string | null;
    redirectsFollowed: false;
    responseBodyRead: false;
};
export declare function diagnoseApiConnectivity(correlationId: string): Promise<ApiConnectivityDiagnostic>;
export declare function dispatchApiConnectivityDiagnostic(correlationId: string, parameters: Record<string, unknown>, configuredTenant: string | undefined): Promise<{
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
}>;
//# sourceMappingURL=apiConnectivityDiagnostic.d.ts.map