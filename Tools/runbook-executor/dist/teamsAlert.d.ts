export type AlertSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export interface TeamsAlertContext {
    correlationId: string;
    severity: AlertSeverity;
    topic: string;
    event: string;
    runbookId?: string;
    status?: string;
}
type FetchLike = typeof fetch;
export interface TeamsAlertOptions {
    attempts?: number;
    timeoutMs?: number;
    retryDelayMs?: number;
}
export declare function requiresTeamsAlert(severity: AlertSeverity, event: string): boolean;
export declare function postTeamsAlert(webhookUrl: string, context: TeamsAlertContext, fetchImpl?: FetchLike, options?: TeamsAlertOptions): Promise<void>;
export {};
//# sourceMappingURL=teamsAlert.d.ts.map