import type { Pool, PoolClient } from './sqlFacade';
import { z } from 'zod';
import { type ApprovalEnvelope, type TrustedAuthority, type ApprovalNonceStore } from './approvalEnvelope';
import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { type PreflightConfig } from './pnrPreflight';
export declare const FABRIC_AMOUNT_MIGRATION_ID = "RB-FABRICDB-AMOUNT-MIGRATE-001";
export declare const FABRIC_AMOUNT_MIGRATION_SHA256 = "da44e2ce97eed35fb47b695fb25e3aa603d9fc29c18c4d2056e17bfea690873d";
export declare const FABRIC_AMOUNT_MIGRATION_NAME = "20260918000002_ShadowLedgerAmountNumeric";
export declare const fabricAmountMigrationSchema: z.ZodObject<{
    host: z.ZodLiteral<"korenet-sql-san-prod.database.windows.net">;
    database: z.ZodLiteral<"KoreNetProd">;
    migrationPath: z.ZodLiteral<"Fabric.Data/Migrations/SqlServer/20260918000002_ShadowLedgerAmountNumeric.sql">;
    migrationSha256: z.ZodString;
    sourceCommit: z.ZodString;
    expectedColumnsSha256: z.ZodString;
    correlationId: z.ZodString;
    idempotencyKey: z.ZodString;
    execute: z.ZodBoolean;
}, "strict", z.ZodTypeAny, {
    host: "korenet-sql-san-prod.database.windows.net";
    correlationId: string;
    execute: boolean;
    database: "KoreNetProd";
    idempotencyKey: string;
    migrationPath: "Fabric.Data/Migrations/SqlServer/20260918000002_ShadowLedgerAmountNumeric.sql";
    migrationSha256: string;
    sourceCommit: string;
    expectedColumnsSha256: string;
}, {
    host: "korenet-sql-san-prod.database.windows.net";
    correlationId: string;
    execute: boolean;
    database: "KoreNetProd";
    idempotencyKey: string;
    migrationPath: "Fabric.Data/Migrations/SqlServer/20260918000002_ShadowLedgerAmountNumeric.sql";
    migrationSha256: string;
    sourceCommit: string;
    expectedColumnsSha256: string;
}>;
export type FabricAmountMigrationRequest = z.infer<typeof fabricAmountMigrationSchema>;
type ApprovalState = 'NOT_ACCEPTED' | 'ACCEPTED' | 'UNKNOWN';
export type FabricAmountMigrationDependencies = {
    tenantId: string;
    loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
    nonceStore: ApprovalNonceStore;
    receiptSigner: ApprovalReceiptSigner;
    preflight: PreflightConfig;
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
/** Returns the reviewed statements with the transaction wrapper removed; the handler owns the transaction. */
export declare function fabricAmountMigrationBody(bytes: Buffer, expectedSha256: string): string;
export declare function fabricAmountReceiptStatements(): readonly string[];
/** Hashes the declared type of both monetary columns, so a converted table cannot match an unconverted expectation. */
export declare function fingerprintAmountColumns(client: PoolClient): Promise<string>;
export declare class FabricAmountMigration {
    private readonly pool;
    private readonly dependencies;
    constructor(pool: Pool, dependencies: FabricAmountMigrationDependencies);
    private currentAuthorities;
    private assertTarget;
    private readReceipt;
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
            runbookId: z.ZodLiteral<"RB-FABRICDB-AMOUNT-MIGRATE-001">;
            tenantId: z.ZodString;
            correlationId: z.ZodString;
            host: z.ZodString;
            database: z.ZodString;
            migrationSha256: z.ZodString;
            sourceCommit: z.ZodString;
            parametersSha256: z.ZodString;
            beforeColumnsSha256: z.ZodString;
            afterColumnsSha256: z.ZodString;
        }, z.ZodTypeAny, "passthrough">;
        executionAuthorized: false;
        reason?: undefined;
    }>;
    run(input: unknown, approval?: {
        confirmationPhrase: string;
        envelope: ApprovalEnvelope;
    }): Promise<{
        status: "ALREADY_APPLIED";
        receipt: unknown;
        applied?: undefined;
        parametersSha256?: undefined;
        beforeColumnsSha256?: undefined;
    } | {
        status: "VERIFIED_FOR_REVIEW";
        applied: boolean;
        parametersSha256: string;
        beforeColumnsSha256: string;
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
            beforeColumnsSha256: string;
            afterColumnsSha256: string;
            acceptanceReceipt: import("./approvalAcceptanceReceipt").ApprovalAcceptanceReceipt;
        };
        applied?: undefined;
        parametersSha256?: undefined;
        beforeColumnsSha256?: undefined;
    }>;
}
export {};
//# sourceMappingURL=fabricAmountMigration.d.ts.map