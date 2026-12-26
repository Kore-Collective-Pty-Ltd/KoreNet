import { type ConnectionPool } from 'mssql';
export declare const EXECUTOR_SQLSERVER_SCHEMA_MIGRATION = "executor-persistence-v2";
export declare function migrateExecutorSchemaSqlServer(pool: ConnectionPool, expectedDatabase: string, schema: string): Promise<{
    database: string;
    migrationId: string;
    sha256: string;
    applied: boolean;
    verified: boolean;
}>;
//# sourceMappingURL=executorSqlServerSchemaMigration.d.ts.map