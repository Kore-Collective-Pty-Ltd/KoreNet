interface PgQueryResult {
    rows: Record<string, unknown>[];
}
interface PgClient {
    query(sql: string, params?: unknown[]): Promise<PgQueryResult>;
    release(): void;
}
interface PgPool {
    connect(): Promise<PgClient>;
}
export declare const EXECUTOR_SCHEMA_MIGRATION = "executor-persistence-v1";
export declare function migrateExecutorSchema(pool: PgPool, expectedDatabase: string, schema: string): Promise<{
    database: string;
    migrationId: string;
    sha256: string;
    applied: boolean;
    verified: boolean;
}>;
export {};
//# sourceMappingURL=executorSchemaMigration.d.ts.map