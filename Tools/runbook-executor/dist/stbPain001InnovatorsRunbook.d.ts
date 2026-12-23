import { H2hTransportConfig, HttpsRequest } from './h2hTransport';
export declare const STB_PAIN001_INNOVATORS_RUNBOOK_ID = "RB-STB-PAIN001-INNOVATORS-2720M-ZAR-001";
export declare const STB_H2H_TENANT: "standardbank@korenet.cloud";
export type StbPain001InnovatorsResult = {
    status: 'COMPLETED';
    runbookId: typeof STB_PAIN001_INNOVATORS_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: false;
    movementExecuted: false;
    bankInstructionSent: true;
    paymentOrSettlementTriggered: true;
    executionStatus: 'SUBMITTED_PENDING_BANK_STATUS';
    tenant: typeof STB_H2H_TENANT;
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
export declare function loadStbH2HConfig(): H2hTransportConfig;
export declare function executeStbPain001Innovators(options: ExecuteOptions): Promise<StbPain001InnovatorsResult>;
export {};
//# sourceMappingURL=stbPain001InnovatorsRunbook.d.ts.map