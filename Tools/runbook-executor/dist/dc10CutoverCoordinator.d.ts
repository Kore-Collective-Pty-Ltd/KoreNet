import { z } from 'zod';
declare const parameters: z.ZodObject<{
    tenantId: z.ZodString;
    correlationId: z.ZodString;
    idempotencyKey: z.ZodString;
    domains: z.ZodArray<z.ZodEnum<["PAYMENT_LIFECYCLE", "SETTLEMENT_STATE", "LEDGER_ENTRIES", "RECONCILIATION_STATE"]>, "many">;
    burnInMinutes: z.ZodNumber;
    backupEvidenceSha256: z.ZodString;
    schemaReadinessEvidenceSha256: z.ZodString;
    phase2SeveranceEvidenceId: z.ZodString;
    expectedRegistrySha256: z.ZodString;
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    correlationId: string;
    idempotencyKey: string;
    phase2SeveranceEvidenceId: string;
    domains: ("PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE")[];
    burnInMinutes: number;
    backupEvidenceSha256: string;
    schemaReadinessEvidenceSha256: string;
    expectedRegistrySha256: string;
}, {
    tenantId: string;
    correlationId: string;
    idempotencyKey: string;
    phase2SeveranceEvidenceId: string;
    domains: ("PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE")[];
    burnInMinutes: number;
    backupEvidenceSha256: string;
    schemaReadinessEvidenceSha256: string;
    expectedRegistrySha256: string;
}>;
export type Dc10Parameters = z.infer<typeof parameters>;
export type Dc10Phase = 'validate' | 'stage-rollback' | 'freeze' | 'final-sync' | 'reconcile' | 'flip' | 'burn-in' | 'rollback-freeze' | 'reverse-sync' | 'restore-authority' | 'resume-postgres';
declare const evidenceSchema: z.ZodObject<{
    tenantId: z.ZodString;
    correlationId: z.ZodString;
    phase: z.ZodString;
    status: z.ZodLiteral<"PASS">;
    domains: z.ZodArray<z.ZodEnum<["PAYMENT_LIFECYCLE", "SETTLEMENT_STATE", "LEDGER_ENTRIES", "RECONCILIATION_STATE"]>, "many">;
    evidenceSha256: z.ZodString;
    details: z.ZodRecord<z.ZodString, z.ZodUnknown>;
}, "strict", z.ZodTypeAny, {
    status: "PASS";
    tenantId: string;
    correlationId: string;
    phase: string;
    domains: ("PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE")[];
    evidenceSha256: string;
    details: Record<string, unknown>;
}, {
    status: "PASS";
    tenantId: string;
    correlationId: string;
    phase: string;
    domains: ("PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE")[];
    evidenceSha256: string;
    details: Record<string, unknown>;
}>;
export type Dc10Evidence = z.infer<typeof evidenceSchema>;
export interface Dc10Controls {
    invoke(phase: Dc10Phase, input: Dc10Parameters, prior: Dc10Evidence[], mode: 'cutover' | 'rollback'): Promise<unknown>;
    audit(event: Record<string, unknown>): Promise<void>;
}
export declare function coordinateDc10Cutover(raw: Dc10Parameters, confirmationPhrase: string, controls: Dc10Controls, mode?: 'cutover' | 'rollback'): Promise<{
    status: string;
    evidence: {
        status: "PASS";
        tenantId: string;
        correlationId: string;
        phase: string;
        domains: ("PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE")[];
        evidenceSha256: string;
        details: Record<string, unknown>;
    }[];
}>;
export declare function dc10HttpsControls(input: {
    endpoint: string;
    authorization: string;
    approvalEnvelope: Record<string, unknown>;
    audit: Dc10Controls['audit'];
    transport?: typeof fetch;
}): Dc10Controls;
export {};
//# sourceMappingURL=dc10CutoverCoordinator.d.ts.map