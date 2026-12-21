import {
  createSqlExecutorPersistence,
  type SqlExecutorPersistence,
} from './executorPersistenceSql';

export type ExecutionPhase = 'ACCEPTED' | 'COMPLETED' | 'FAILED' | 'UNKNOWN';
export type ExecutionClaim = {
  tenantId: string;
  correlationId: string;
  runbookId: string;
  idempotencyKey: string;
  parametersSha256: string;
  authorityId: string;
  acceptanceReceipt: unknown;
};

/**
 * Durable executor store contract. Production persistence is Azure SQL /
 * SQL Server only — implemented by SqlExecutorPersistence (mssql) via
 * createExecutorPersistence. The legacy PostgreSQL store was removed; a
 * postgres:// connection string now fails closed at provider detection.
 */
export interface ExecutorPersistence {
  readonly database: string;
  migrate(schema: string): Promise<unknown>;
  assertReady(): Promise<void>;
  claim(input: ExecutionClaim): Promise<boolean>;
  finish(tenantId: string, correlationId: string, phase: ExecutionPhase, result: unknown): Promise<void>;
  claimOperation(input: {
    tenantId: string; correlationId: string; runbookId: string; reference: string;
    idempotencyId: string; payloadSha256: string; bindingSha256: string;
  }): Promise<boolean>;
  getRun(tenantId: string, correlationId: string): Promise<Record<string, unknown> | null>;
  unresolved(tenantId: string, limit?: number): Promise<Record<string, unknown>[]>;
  putArtifact(tenantId: string, correlationId: string, name: string, content: Buffer): Promise<string>;
  getArtifact(tenantId: string, correlationId: string, name: string): Promise<Buffer | null>;
}

export type ExecutorStore = ExecutorPersistence;

export type ExecutorStoreProvider = 'sqlserver';

export function executorStoreProvider(env: NodeJS.ProcessEnv): ExecutorStoreProvider {
  const connectionString = (env['EXECUTOR_SQL_CONNECTION_STRING'] ?? env['KORENET_SQL_CONNECTION_STRING'] ?? '').trim();
  if (/^postgres(ql)?:\/\//i.test(connectionString)) {
    throw new Error('Executor persistence is Azure SQL only; postgres:// connections are not supported');
  }
  if (/(^|;)\s*(Server|Data Source)\s*=/i.test(connectionString)) return 'sqlserver';
  throw new Error('Executor database connection must be an ADO.NET sqlserver connection string');
}

export function createExecutorPersistence(env: NodeJS.ProcessEnv, onIdleError: () => void): ExecutorStore {
  executorStoreProvider(env);
  return createSqlExecutorPersistence(env, onIdleError) as SqlExecutorPersistence & ExecutorPersistence;
}
