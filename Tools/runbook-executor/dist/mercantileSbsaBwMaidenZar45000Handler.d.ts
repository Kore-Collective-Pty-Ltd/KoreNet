import { z } from 'zod';
export declare const MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID = "RB-MERCANTILE-SBSA-BW-MAIDEN-ZAR45000-001";
declare const requestSchema: z.ZodObject<{
    amount: z.ZodLiteral<"45000.00">;
    currency: z.ZodLiteral<"ZAR">;
    sourceBic: z.ZodLiteral<"LISAZAJJ">;
    sourceAccountRef: z.ZodLiteral<"77777777">;
    destinationBic: z.ZodLiteral<"SBZAZAJJ">;
    destinationAccountRef: z.ZodLiteral<"10277185279">;
    beneficiaryId: z.ZodLiteral<"BEN-SBZA-10277185279">;
    reference: z.ZodString;
    correlationId: z.ZodString;
    causationId: z.ZodString;
    tenantId: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    correlationId: string;
    causationId: string;
    execute: boolean;
    amount: "45000.00";
    currency: "ZAR";
    reference: string;
    beneficiaryId: "BEN-SBZA-10277185279";
    sourceBic: "LISAZAJJ";
    sourceAccountRef: "77777777";
    destinationBic: "SBZAZAJJ";
    destinationAccountRef: "10277185279";
}, {
    tenantId: string;
    correlationId: string;
    causationId: string;
    amount: "45000.00";
    currency: "ZAR";
    reference: string;
    beneficiaryId: "BEN-SBZA-10277185279";
    sourceBic: "LISAZAJJ";
    sourceAccountRef: "77777777";
    destinationBic: "SBZAZAJJ";
    destinationAccountRef: "10277185279";
    execute?: boolean | undefined;
}>;
export type MercantileSbsaRequest = z.infer<typeof requestSchema>;
export interface MercantileSbsaResult {
    status: 'VALIDATED_NOT_SUBMITTED' | 'BLOCKED';
    runbookId: typeof MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    executionStatus: 'NOT_SUBMITTED';
    submissionAttempted: false;
    movementExecuted: false;
    nodeCrossingCreated: false;
    nodeCrossingSettled: false;
    internrailsPosted: false;
    beneficiaryCreditConfirmed: false;
    fingerprint: string;
    reason?: 'LIVE_NODE_CROSSING_ADAPTER_NOT_VERIFIED';
}
export declare function handleMercantileSbsaRequest(input: unknown, now?: Date): MercantileSbsaResult;
export {};
//# sourceMappingURL=mercantileSbsaBwMaidenZar45000Handler.d.ts.map