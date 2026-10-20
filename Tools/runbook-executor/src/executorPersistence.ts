import { createSqlExecutorPersistence, SqlExecutorPersistence } from './executorPersistenceSql';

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

// Structural alias: the live executor store is the Azure SQL implementation.
// Existing `Pick<ExecutorPersistence, ...>` consumers keep the same shape.
export type ExecutorPersistence = SqlExecutorPersistence;

export type ExecutorStore =
  Omit<Pick<ExecutorPersistence, 'assertReady' | 'claim' | 'finish'
    | 'claimOperation' | 'getRun' | 'unresolved' | 'putArtifact' | 'getArtifact'>, never>
  & {
    readonly kind: 'mssql';
    migrate(schema: string): Promise<{
      database: string; migrationId: string; sha256: string; applied: boolean; verified: boolean;
    }>;
  };

export function createExecutorPersistence(env: NodeJS.ProcessEnv, onIdleError: () => void): ExecutorStore {
  return createSqlExecutorPersistence(env, onIdleError);
}
