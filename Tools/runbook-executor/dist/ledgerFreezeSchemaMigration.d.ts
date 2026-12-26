import type { Pool, PoolClient } from './sqlFacade';
import { z } from 'zod';
import { type ApprovalEnvelope, type TrustedAuthority, type ApprovalNonceStore } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { type PreflightConfig } from './pnrPreflight';
export declare const LEDGER_FREEZE_MIGRATION_ID = "RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001";
export declare const LEDGER_FREEZE_MIGRATION_SHA256 = "4963191ae5ffc96732031273f267080154fd9ba365dcc9a2254fa0fde32746fb";
export declare const ledgerFreezeMigrationSchema: z.ZodObject<{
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
}>;
export type LedgerFreezeMigrationRequest = z.infer<typeof ledgerFreezeMigrationSchema>;
export interface LedgerFreezeMigrationEvidence {
    inspectPrerequisites?(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient): Promise<{
        verified: boolean;
        checks: Array<{
            kind: string;
            verified: boolean;
            blocker: string | null;
        }>;
        blockers: string[];
        executionAuthorized: false;
    }>;
    verifyPrerequisites(request: LedgerFreezeMigrationRequest, artifact: Buffer, client: PoolClient): Promise<void>;
    verifyInstalled(request: LedgerFreezeMigrationRequest, client: PoolClient): Promise<void>;
}
type ApprovalState = 'NOT_ACCEPTED' | 'ACCEPTED' | 'UNKNOWN';
export type MigrationDependencies = {
    tenantId: string;
    loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
    nonceStore: ApprovalNonceStore;
    receiptSigner: ApprovalReceiptSigner;
    preflight: PreflightConfig;
    evidence: LedgerFreezeMigrationEvidence;
    reportFailure(event: {
        correlationId: string;
        tenantId: string;
        timestampUtc: string;
        source: string;
        severity: 'CRITICAL';
        eventType: string;
        outcome: 'NOT_STARTED' | 'ROLLED_BACK' | 'UNKNOWN';
        approvalState: ApprovalState;
    }): Promise<void>;
};
export declare function ledgerFreezeMigrationBody(bytes: Buffer, expectedSha256: string): string;
export declare function ledgerFreezeMigrationStatements(bytes: Buffer, expectedSha256: string): readonly string[];
export declare class LedgerFreezeSchemaMigration {
    private readonly pool;
    private readonly dependencies;
    constructor(pool: Pool, dependencies: MigrationDependencies);
    private currentAuthorities;
    reconcile(input: unknown, authorizeRead: (scope: {
        tenantId: string;
        correlationId: string;
        migrationCorrelationId: string;
        runbookId: string;
        host: string;
        database: string;
        parametersSha256: string;
    }) => Promise<void>): Promise<{
        status: "UNKNOWN";
        reason: string;
        receipt?: undefined;
        executionAuthorized?: undefined;
    } | {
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
    run(input: unknown, approval?: {
        confirmationPhrase: string;
        envelope: ApprovalEnvelope;
    }): Promise<{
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
}
export {};
//# sourceMappingURL=ledgerFreezeSchemaMigration.d.ts.map