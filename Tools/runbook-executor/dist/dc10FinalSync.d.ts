import { spawnSync } from 'node:child_process';
import { z } from 'zod';
declare const inputSchema: z.ZodObject<{
    domain: z.ZodEnum<["PAYMENT_LIFECYCLE", "SETTLEMENT_STATE", "LEDGER_ENTRIES", "RECONCILIATION_STATE"]>;
    correlationId: z.ZodString;
    idempotencyKey: z.ZodString;
    backupEvidenceSha256: z.ZodString;
    schemaReadinessEvidenceSha256: z.ZodString;
    execute: z.ZodDefault<z.ZodBoolean>;
}, "strict", z.ZodTypeAny, {
    correlationId: string;
    execute: boolean;
    idempotencyKey: string;
    domain: "PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE";
    backupEvidenceSha256: string;
    schemaReadinessEvidenceSha256: string;
}, {
    correlationId: string;
    idempotencyKey: string;
    domain: "PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE";
    backupEvidenceSha256: string;
    schemaReadinessEvidenceSha256: string;
    execute?: boolean | undefined;
}>;
export type FinalSyncInput = z.input<typeof inputSchema>;
export declare function validateDc10FinalSyncReport(raw: string, requested: FinalSyncInput): {
    correlationId: string;
    domain: "PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE";
    status: "PLAN" | "APPLIED";
    evidenceSha256: string;
    tablesChecked: number;
    copyReconciled: boolean;
    financialReproofVerified: boolean;
    authorityCutover: boolean;
};
export declare function runDc10FinalSync(requested: FinalSyncInput, runtime: {
    repoRoot: string;
    env: NodeJS.ProcessEnv;
    python: string;
}, runner?: typeof spawnSync): {
    correlationId: string;
    domain: "PAYMENT_LIFECYCLE" | "SETTLEMENT_STATE" | "LEDGER_ENTRIES" | "RECONCILIATION_STATE";
    status: "PLAN" | "APPLIED";
    evidenceSha256: string;
    tablesChecked: number;
    copyReconciled: boolean;
    financialReproofVerified: boolean;
    authorityCutover: boolean;
};
export {};
//# sourceMappingURL=dc10FinalSync.d.ts.map