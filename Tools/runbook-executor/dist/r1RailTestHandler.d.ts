import { z } from 'zod';
declare const requestSchema: z.ZodObject<{
    testId: z.ZodEnum<["R1-FNB-RTGS", "R1-FNB-PASA", "R1-FNB-PAYSHAP", "R1-INTERBANK-RTGS", "R1-INTERBANK-PASA", "R1-INTERBANK-PAYSHAP"]>;
    amount: z.ZodLiteral<"1.00">;
    currency: z.ZodLiteral<"ZAR">;
    environment: z.ZodEnum<["QA", "LIVE"]>;
    reference: z.ZodString;
    correlationId: z.ZodString;
    causationId: z.ZodString;
    tenantId: z.ZodString;
    evidenceReference: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    correlationId: string;
    causationId: string;
    execute: boolean;
    amount: "1.00";
    currency: "ZAR";
    reference: string;
    environment: "QA" | "LIVE";
    evidenceReference: string;
    testId: "R1-FNB-RTGS" | "R1-FNB-PASA" | "R1-FNB-PAYSHAP" | "R1-INTERBANK-RTGS" | "R1-INTERBANK-PASA" | "R1-INTERBANK-PAYSHAP";
}, {
    tenantId: string;
    correlationId: string;
    causationId: string;
    amount: "1.00";
    currency: "ZAR";
    reference: string;
    environment: "QA" | "LIVE";
    evidenceReference: string;
    testId: "R1-FNB-RTGS" | "R1-FNB-PASA" | "R1-FNB-PAYSHAP" | "R1-INTERBANK-RTGS" | "R1-INTERBANK-PASA" | "R1-INTERBANK-PAYSHAP";
    execute?: boolean | undefined;
}>;
export type R1RailTestRequest = z.infer<typeof requestSchema>;
export type R1Rail = 'RTGS' | 'PASA' | 'PAYSHAP';
export type R1AccountAlias = 'KC-FNB' | 'BWM-FNB' | 'BWM-STD-SIGNATURE';
export interface R1ResolvedAccount {
    alias: R1AccountAlias;
    accountId: string;
    bank: 'FNB' | 'STANDARD_BANK';
    currency: 'ZAR';
    active: boolean;
}
export interface R1Instruction {
    request: R1RailTestRequest;
    rail: R1Rail;
    source: R1ResolvedAccount;
    destination: R1ResolvedAccount;
    fingerprint: string;
}
export interface R1BankAcknowledgement {
    disposition: 'ACCEPTED' | 'REJECTED';
    rail: R1Rail;
    environment: 'QA' | 'LIVE';
    reference: string;
    bankReference: string;
    bankEvidenceReference: string;
    amount: '1.00';
    currency: 'ZAR';
}
export interface R1TestResult {
    testId: R1RailTestRequest['testId'];
    correlationId: string;
    status: 'VALIDATED_NOT_SUBMITTED' | 'SUBMITTED_AWAITING_CREDIT' | 'REJECTED' | 'UNKNOWN';
    submissionAttempted: boolean;
    certificationStatus: 'NOT_ESTABLISHED';
    bankReference?: string;
    bankEvidenceReference?: string;
}
export interface R1AuditEvent {
    eventType: string;
    correlationId: string;
    causationId: string;
    tenantId: string;
    timestampUtc: string;
    severity: 'LOW' | 'HIGH';
    topic: 'quest-decision-log' | 'korenet-payment-errors';
    testId: R1RailTestRequest['testId'];
    fingerprint?: string;
}
export interface R1RailTestDependencies {
    resolveAccount(alias: R1AccountAlias, tenantId: string): Promise<R1ResolvedAccount>;
    verifyEvidence(instruction: R1Instruction): Promise<void>;
    authorizeExecution(instruction: R1Instruction): Promise<void>;
    claimSubmission(tenantId: string, reference: string, fingerprint: string): Promise<boolean>;
    submit(instruction: R1Instruction): Promise<R1BankAcknowledgement>;
    recordResult(instruction: R1Instruction, result: R1TestResult): Promise<void>;
    publishAudit(event: R1AuditEvent): Promise<void>;
    alertOps(event: R1AuditEvent): Promise<void>;
}
export declare function handleR1RailTest(input: unknown, dependencies: R1RailTestDependencies): Promise<R1TestResult>;
export {};
//# sourceMappingURL=r1RailTestHandler.d.ts.map