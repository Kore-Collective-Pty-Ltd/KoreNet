import { Pool, type PoolClient } from './sqlFacade';
import { type ApprovalEnvelope, type ApprovalNonceStore, type TrustedAuthority } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { type PreflightConfig } from './pnrPreflight';
export declare const FNB_SYNC_PREREQUISITES_ID = "RB-FNB-SYNC-PREREQUISITES-001";
export declare const FNB_SYNC_PREREQUISITE_STATEMENTS: readonly string[];
export declare const FNB_SYNC_PREREQUISITES_SHA256: string;
type AuditEvent = {
    runbookId: string;
    tenantId: string;
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    source: string;
    statementsSha256: string;
    eventType: string;
    outcome: string;
    severity: 'INFO' | 'HIGH';
};
type Dependencies = {
    tenantId: string;
    preflight: PreflightConfig;
    currentAuthorities(authorityId: string): Promise<readonly TrustedAuthority[]>;
    nonceStore: ApprovalNonceStore;
    receiptSigner: ApprovalReceiptSigner;
    report(event: AuditEvent): Promise<void>;
    assertPoolHealthy?(): void;
};
export declare function fnbSyncOuterApprovalOptions(runbookId: string): {
    consumeNonce: boolean;
} | undefined;
export declare function dispatchFnbSyncPrerequisites(input: unknown, correlationId: string, confirmationPhrase: string, envelope: ApprovalEnvelope, dependencies: Omit<Dependencies, 'tenantId' | 'preflight'> & {
    env: NodeJS.ProcessEnv;
}): Promise<{
    status: string;
    executionAuthorized: boolean;
    statementsSha256: string;
    acceptanceReceipt?: undefined;
    financialExecution?: undefined;
} | {
    status: string;
    statementsSha256: string;
    acceptanceReceipt: import("./approvalAcceptanceReceipt").ApprovalAcceptanceReceipt;
    financialExecution: boolean;
    executionAuthorized?: undefined;
}>;
export declare function verifyFnbSyncPrerequisites(client: PoolClient): Promise<void>;
export declare class FnbSyncPrerequisites {
    private readonly pool;
    private readonly dependencies;
    constructor(pool: Pool, dependencies: Dependencies);
    run(input: unknown, approval?: {
        confirmationPhrase: string;
        envelope: ApprovalEnvelope;
    }): Promise<{
        status: string;
        executionAuthorized: boolean;
        statementsSha256: string;
        acceptanceReceipt?: undefined;
        financialExecution?: undefined;
    } | {
        status: string;
        statementsSha256: string;
        acceptanceReceipt: import("./approvalAcceptanceReceipt").ApprovalAcceptanceReceipt;
        financialExecution: boolean;
        executionAuthorized?: undefined;
    }>;
}
export {};
//# sourceMappingURL=fnbSyncPrerequisites.d.ts.map