import { H2hTransportConfig, HttpsRequest } from './h2hTransport';
export declare const CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID = "RB-CAPITEC-H2H-PAIN001-TEST-001";
export declare const CAPITEC_H2H_TENANT: "capitec@korenet.cloud";
export type CapitecH2HPain001Result = {
    status: 'COMPLETED';
    runbookId: typeof CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: false;
    movementExecuted: false;
    bankInstructionSent: true;
    paymentOrSettlementTriggered: true;
    executionStatus: 'SUBMITTED_PENDING_BANK_STATUS';
    tenant: typeof CAPITEC_H2H_TENANT;
    uetr: string;
    endToEndId: string;
    messageId: string;
    bankPaymentId: string;
    bankStatus: string;
    instructionHash: string;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    config?: H2hTransportConfig;
    request?: HttpsRequest;
};
export declare function loadCapitecH2HConfig(): H2hTransportConfig;
export declare function executeCapitecH2HPain001(options: ExecuteOptions): Promise<CapitecH2HPain001Result>;
export {};
//# sourceMappingURL=capitecH2HPain001Runbook.d.ts.map