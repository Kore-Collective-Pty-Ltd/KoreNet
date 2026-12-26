import sql from 'mssql';
import type { ExecutionClaim, ExecutionPhase } from './executorPersistence';
export declare const EXECUTOR_SCHEMA_MIGRATION = "executor-persistence-v1";
export declare class SqlExecutorPersistence {
    private readonly pool;
    readonly database: string;
    readonly kind: "mssql";
    constructor(pool: sql.ConnectionPool, database: string);
    private ensureConnected;
    migrate(schema: string): Promise<{
        database: string;
        migrationId: string;
        sha256: string;
        applied: boolean;
        verified: boolean;
    }>;
    assertReady(): Promise<void>;
    claim(input: ExecutionClaim): Promise<boolean>;
    finish(tenantId: string, correlationId: string, phase: ExecutionPhase, result: unknown): Promise<void>;
    claimOperation(input: {
        tenantId: string;
        correlationId: string;
        runbookId: string;
        reference: string;
        idempotencyId: string;
        payloadSha256: string;
        bindingSha256: string;
    }): Promise<boolean>;
    getRun(tenantId: string, correlationId: string): Promise<Record<string, unknown> | null>;
    unresolved(tenantId: string, limit?: number): Promise<Record<string, unknown>[]>;
    putArtifact(tenantId: string, correlationId: string, name: string, content: Buffer): Promise<string>;
    getArtifact(tenantId: string, correlationId: string, name: string): Promise<Buffer | null>;
}
export declare function executorSqlConfig(env: NodeJS.ProcessEnv): sql.config;
export declare function createSqlExecutorPersistence(env: NodeJS.ProcessEnv, onIdleError: () => void): SqlExecutorPersistence;
//# sourceMappingURL=executorPersistenceSql.d.ts.map