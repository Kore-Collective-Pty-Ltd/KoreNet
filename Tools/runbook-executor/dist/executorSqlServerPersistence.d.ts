import { type ConnectionPool } from 'mssql';
import type { ExecutionClaim, ExecutionPhase } from './executorPersistence';
export declare class ExecutorSqlServerPersistence {
    private readonly pool;
    readonly database: string;
    constructor(pool: ConnectionPool, database: string);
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
//# sourceMappingURL=executorSqlServerPersistence.d.ts.map