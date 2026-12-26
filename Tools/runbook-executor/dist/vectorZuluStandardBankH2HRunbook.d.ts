export declare const VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID = "RB-VECTOR-ZULU-STANDARD-BANK-H2H-001";
declare const KORENET_TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c";
declare const STANDARD_BANK_H2H_RAIL = "STANDARD_BANK_H2H";
declare const PAIN_001_MESSAGE_TYPE = "pain.001.001.09";
export type VectorZuluStandardBankH2HResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID;
    correlationId: string;
    causationId: string;
    tenantId: typeof KORENET_TENANT_ID;
    timestampUtc: string;
    eventType: 'VECTOR_ZULU_STANDARD_BANK_H2H_INSTRUCTION_VALIDATED';
    verificationOnly: true;
    executionStatus: 'VALIDATED_PENDING_AUTHORIZED_BANK_SUBMISSION';
    rail: typeof STANDARD_BANK_H2H_RAIL;
    messageType: typeof PAIN_001_MESSAGE_TYPE;
    transmitted: false;
    bankInstructionSent: false;
    paymentOrSettlementTriggered: false;
    movementExecuted: false;
    instructionSummary: {
        validationEvidenceSha256: string;
        pain001Sha256: string;
    };
};
export type VectorZuluStandardBankH2HOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
};
export declare function validateVectorZuluStandardBankH2HInstruction(options: VectorZuluStandardBankH2HOptions): VectorZuluStandardBankH2HResult;
export {};
//# sourceMappingURL=vectorZuluStandardBankH2HRunbook.d.ts.map