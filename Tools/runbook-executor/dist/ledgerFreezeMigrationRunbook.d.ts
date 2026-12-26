import { Pool } from './sqlFacade';
import { z } from 'zod';
import { type ApprovalEnvelope, type ApprovalVerificationOptions, type TrustedAuthority } from './approvalEnvelope';
import { type MigrationDependencies } from './ledgerFreezeSchemaMigration';
export { LEDGER_FREEZE_MIGRATION_ID } from './ledgerFreezeSchemaMigration';
export declare const LEDGER_FREEZE_RECOVERY_ID = "RB-LEDGER-FREEZE-RECOVERY-001";
export declare const ledgerFreezeRecoverySchema: z.ZodObject<{
    tenantId: z.ZodString;
    correlationId: z.ZodString;
    request: z.ZodEffects<z.ZodObject<{
        host: z.ZodLiteral<"korenet-sql-san-prod.database.windows.net">;
        database: z.ZodLiteral<"KoreNetProd">;
        migrationPath: z.ZodLiteral<"Tools/runbook-executor/ledger-freeze.sql">;
        migrationSha256: z.ZodString;
        sourceCommit: z.ZodString;
        expectedSchemaSha256: z.ZodString;
        recoveryEvidenceSha256: z.ZodString;
        azureAcceptanceEvidenceSha256: z.ZodString;
        roleReviewEvidenceSha256: z.ZodString;
        quiescenceEvidenceSha256: z.ZodString;
        correlationId: z.ZodString;
        idempotencyKey: z.ZodString;
        execute: z.ZodBoolean;
    }, "strict", z.ZodTypeAny, {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Tools/runbook-executor/ledger-freeze.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedSchemaSha256: string;
        recoveryEvidenceSha256: string;
        azureAcceptanceEvidenceSha256: string;
        roleReviewEvidenceSha256: string;
        quiescenceEvidenceSha256: string;
    }, {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Tools/runbook-executor/ledger-freeze.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedSchemaSha256: string;
        recoveryEvidenceSha256: string;
        azureAcceptanceEvidenceSha256: string;
        roleReviewEvidenceSha256: string;
        quiescenceEvidenceSha256: string;
    }>, {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Tools/runbook-executor/ledger-freeze.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedSchemaSha256: string;
        recoveryEvidenceSha256: string;
        azureAcceptanceEvidenceSha256: string;
        roleReviewEvidenceSha256: string;
        quiescenceEvidenceSha256: string;
    }, {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Tools/runbook-executor/ledger-freeze.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedSchemaSha256: string;
        recoveryEvidenceSha256: string;
        azureAcceptanceEvidenceSha256: string;
        roleReviewEvidenceSha256: string;
        quiescenceEvidenceSha256: string;
    }>;
    retryAuditDelivery: z.ZodDefault<z.ZodBoolean>;
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    correlationId: string;
    request: {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Tools/runbook-executor/ledger-freeze.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedSchemaSha256: string;
        recoveryEvidenceSha256: string;
        azureAcceptanceEvidenceSha256: string;
        roleReviewEvidenceSha256: string;
        quiescenceEvidenceSha256: string;
    };
    retryAuditDelivery: boolean;
}, {
    tenantId: string;
    correlationId: string;
    request: {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Tools/runbook-executor/ledger-freeze.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedSchemaSha256: string;
        recoveryEvidenceSha256: string;
        azureAcceptanceEvidenceSha256: string;
        roleReviewEvidenceSha256: string;
        quiescenceEvidenceSha256: string;
    };
    retryAuditDelivery?: boolean | undefined;
}>;
export type LedgerFreezeAuditEvent = {
    eventId: string;
    tenantId: string;
    correlationId: string;
    causationId: string;
    eventType: string;
    timestampUtc: string;
    payload: Record<string, unknown>;
};
type AuditDelivery = (destination: 'EVENTBUS' | 'TEAMS', event: LedgerFreezeAuditEvent) => Promise<void>;
export declare function recoverLedgerFreezeMigration(input: unknown, envelope: ApprovalEnvelope, dependencies: LedgerFreezeRuntimeDependencies & {
    deliverAudit: AuditDelivery;
}): Promise<{
    auditRetried: boolean;
    status: "UNKNOWN";
    reason: string;
    receipt?: undefined;
    executionAuthorized?: undefined;
} | {
    auditRetried: boolean;
    status: "COMMITTED_VISIBLE";
    receipt: z.objectOutputType<{
        runbookId: z.ZodLiteral<"RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001">;
        tenantId: z.ZodString;
        correlationId: z.ZodString;
        host: z.ZodString;
        database: z.ZodString;
        migrationSha256: z.ZodString;
        sourceCommit: z.ZodString;
        parametersSha256: z.ZodString;
        beforeSchemaSha256: z.ZodString;
        afterSchemaSha256: z.ZodString;
    }, z.ZodTypeAny, "passthrough">;
    executionAuthorized: false;
    reason?: undefined;
}>;
export declare function deliverMigrationAudit(pool: Pool, scope: z.infer<typeof ledgerFreezeRecoverySchema>, deliver: AuditDelivery): Promise<void>;
export declare function ledgerFreezeOuterApprovalOptions(runbookId: string): ApprovalVerificationOptions | undefined;
export type LedgerFreezeRuntimeDependencies = Pick<MigrationDependencies, 'nonceStore' | 'receiptSigner' | 'reportFailure'> & {
    env: NodeJS.ProcessEnv;
    loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
    onPoolError(error: Error): void;
};
export declare function executeLedgerFreezeMigrationRunbook(input: unknown, correlationId: string, confirmationPhrase: string, envelope: ApprovalEnvelope, dependencies: LedgerFreezeRuntimeDependencies): Promise<{
    status: "NOT_READY";
    applied: boolean;
    parametersSha256: string;
    inspection: {
        verified: boolean;
        checks: Array<{
            kind: string;
            verified: boolean;
            blocker: string | null;
        }>;
        blockers: string[];
        executionAuthorized: false;
    };
    receipt?: undefined;
} | {
    status: "ALREADY_APPLIED";
    receipt: unknown;
    applied?: undefined;
    parametersSha256?: undefined;
    inspection?: undefined;
} | {
    status: "VERIFIED_FOR_REVIEW";
    applied: boolean;
    parametersSha256: string;
    inspection?: undefined;
    receipt?: undefined;
} | {
    status: "APPLIED";
    receipt: {
        runbookId: string;
        correlationId: string;
        tenantId: string;
        database: "KoreNetProd";
        host: "korenet-sql-san-prod.database.windows.net";
        migrationSha256: string;
        sourceCommit: string;
        parametersSha256: string;
        beforeSchemaSha256: string;
        afterSchemaSha256: string;
        acceptanceReceipt: import("./approvalAcceptanceReceipt").ApprovalAcceptanceReceipt;
    };
    applied?: undefined;
    parametersSha256?: undefined;
    inspection?: undefined;
}>;
//# sourceMappingURL=ledgerFreezeMigrationRunbook.d.ts.map