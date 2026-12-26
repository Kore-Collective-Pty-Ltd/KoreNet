import { z } from 'zod';
import { type ApprovalEnvelope, type ApprovalVerificationOptions, type TrustedAuthority } from './approvalEnvelope';
import { type FabricAmountMigrationDependencies } from './fabricAmountMigration';
export { FABRIC_AMOUNT_MIGRATION_ID } from './fabricAmountMigration';
export declare const FABRIC_AMOUNT_RECOVERY_ID = "RB-FABRICDB-AMOUNT-RECOVERY-001";
export declare const fabricAmountRecoverySchema: z.ZodObject<{
    tenantId: z.ZodString;
    correlationId: z.ZodString;
    request: z.ZodEffects<z.ZodObject<{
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
    }>, {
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
}, "strict", z.ZodTypeAny, {
    tenantId: string;
    correlationId: string;
    request: {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Fabric.Data/Migrations/SqlServer/20260918000002_ShadowLedgerAmountNumeric.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedColumnsSha256: string;
    };
}, {
    tenantId: string;
    correlationId: string;
    request: {
        host: "korenet-sql-san-prod.database.windows.net";
        correlationId: string;
        execute: boolean;
        database: "KoreNetProd";
        idempotencyKey: string;
        migrationPath: "Fabric.Data/Migrations/SqlServer/20260918000002_ShadowLedgerAmountNumeric.sql";
        migrationSha256: string;
        sourceCommit: string;
        expectedColumnsSha256: string;
    };
}>;
export type FabricAmountRuntimeDependencies = Pick<FabricAmountMigrationDependencies, 'nonceStore' | 'receiptSigner' | 'reportFailure'> & {
    env: NodeJS.ProcessEnv;
    loadCurrentAuthorities(): Promise<readonly TrustedAuthority[]>;
    onPoolError(error: Error): void;
};
export declare function fabricAmountOuterApprovalOptions(runbookId: string): ApprovalVerificationOptions | undefined;
export declare function executeFabricAmountMigrationRunbook(input: unknown, correlationId: string, confirmationPhrase: string, envelope: ApprovalEnvelope, dependencies: FabricAmountRuntimeDependencies): Promise<{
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
export declare function recoverFabricAmountMigration(input: unknown, envelope: ApprovalEnvelope, dependencies: FabricAmountRuntimeDependencies): Promise<{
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
//# sourceMappingURL=fabricAmountMigrationRunbook.d.ts.map