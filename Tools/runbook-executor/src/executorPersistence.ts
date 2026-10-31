import { createHash } from 'node:crypto';
import { Pool, type PoolConfig } from 'pg';
import { z } from 'zod';
import { migrateExecutorSchema } from './executorSchemaMigration';

const uuid = z.string().uuid();
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const hash = (value: string | Buffer) => createHash('sha256').update(value).digest('hex');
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

export class ExecutorPersistence {
  constructor(private readonly pool: Pool, readonly database: string) {}

  async migrate(schema: string): Promise<ReturnType<typeof migrateExecutorSchema>> {
    return migrateExecutorSchema(this.pool, this.database, schema);
  }

  async assertReady(): Promise<void> {
    const result = await this.pool.query(
      `SELECT current_database() AS database, version
       FROM executor_persistence.schema_version WHERE singleton = true`,
    );
    if (result.rows.length !== 1 || result.rows[0].database !== this.database || result.rows[0].version !== 1) {
      throw new Error('Executor persistence database or schema version mismatch');
    }
  }

  async claim(input: ExecutionClaim): Promise<boolean> {
    uuid.parse(input.tenantId);
    uuid.parse(input.correlationId);
    digest.parse(input.parametersSha256);
    z.string().min(1).max(200).parse(input.runbookId);
    z.string().min(1).max(256).parse(input.idempotencyKey);
    z.string().min(1).max(256).parse(input.authorityId);
    const result = await this.pool.query(
      `INSERT INTO executor_persistence.runs
       (tenant_id, correlation_id, runbook_id, idempotency_key_sha256, parameters_sha256, authority_id, acceptance_receipt)
       VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
       ON CONFLICT DO NOTHING RETURNING correlation_id`,
      [input.tenantId, input.correlationId, input.runbookId, hash(input.idempotencyKey),
        input.parametersSha256, input.authorityId, JSON.stringify(input.acceptanceReceipt ?? null)],
    );
    return result.rowCount === 1;
  }

  async finish(tenantId: string, correlationId: string, phase: ExecutionPhase, result: unknown): Promise<void> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    z.enum(['ACCEPTED', 'COMPLETED', 'FAILED', 'UNKNOWN']).parse(phase);
    const serialized = JSON.stringify(result);
    if (serialized === undefined || Buffer.byteLength(serialized) > 4 * 1024 * 1024) {
      throw new Error('Executor result must be JSON within the 4 MiB limit');
    }
    const updated = await this.pool.query(
      `UPDATE executor_persistence.runs
      SET phase = $3, result = $4, result_sha256 = $5, recorded_at = clock_timestamp()
       WHERE tenant_id = $1 AND correlation_id = $2 AND phase = 'DISPATCHING'
       RETURNING correlation_id`,
      [tenantId, correlationId, phase, serialized, hash(serialized)],
    );
    if (updated.rowCount !== 1) throw new Error('Executor result cannot overwrite an existing outcome or missing claim');
  }

  async claimOperation(input: {
    tenantId: string; correlationId: string; runbookId: string; reference: string;
    idempotencyId: string; payloadSha256: string; bindingSha256: string;
  }): Promise<boolean> {
    uuid.parse(input.tenantId);
    uuid.parse(input.correlationId);
    uuid.parse(input.idempotencyId);
    digest.parse(input.payloadSha256);
    digest.parse(input.bindingSha256);
    z.string().min(1).max(256).parse(input.reference);
    const result = await this.pool.query(
      `INSERT INTO executor_persistence.operation_claims
       (tenant_id, correlation_id, runbook_id, reference_sha256, idempotency_id, payload_sha256, binding_sha256)
       SELECT $1, $2, $3, $4, $5, $6, $7
       FROM executor_persistence.runs
       WHERE tenant_id = $1 AND correlation_id = $2 AND runbook_id = $3 AND phase = 'DISPATCHING'
       ON CONFLICT DO NOTHING RETURNING correlation_id`,
      [input.tenantId, input.correlationId, input.runbookId, hash(input.reference), input.idempotencyId,
        input.payloadSha256, input.bindingSha256],
    );
    return result.rowCount === 1;
  }

  async getRun(tenantId: string, correlationId: string): Promise<Record<string, unknown> | null> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    const result = await this.pool.query(
      `SELECT runbook_id, phase, parameters_sha256, result, result_sha256, created_at, recorded_at
       FROM executor_persistence.runs WHERE tenant_id = $1 AND correlation_id = $2`,
      [tenantId, correlationId],
    );
    const row = result.rows[0];
    if (!row) return null;
    if (row.result !== null) {
      if (typeof row.result !== 'string' || hash(row.result) !== row.result_sha256) {
        throw new Error('Executor outcome integrity verification failed');
      }
      return { ...row, result: JSON.parse(row.result) };
    }
    return row;
  }

  async unresolved(tenantId: string, limit = 100): Promise<Record<string, unknown>[]> {
    uuid.parse(tenantId);
    z.number().int().min(1).max(1000).parse(limit);
    const result = await this.pool.query(
      `SELECT correlation_id, runbook_id, phase, parameters_sha256, created_at, recorded_at
       FROM executor_persistence.runs
       WHERE tenant_id = $1 AND phase IN ('DISPATCHING', 'ACCEPTED', 'UNKNOWN')
       ORDER BY created_at, correlation_id LIMIT $2`, [tenantId, limit],
    );
    return result.rows;
  }

  async putArtifact(tenantId: string, correlationId: string, name: string, content: Buffer): Promise<string> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    z.string().min(1).max(512).parse(name);
    if (content.length > 64 * 1024 * 1024) throw new Error('Executor evidence exceeds the 64 MiB limit');
    const sha256 = hash(content);
    await this.pool.query(
      `INSERT INTO executor_persistence.artifacts (tenant_id, correlation_id, name, content_sha256, content)
       VALUES ($1, $2, $3, $4, $5) ON CONFLICT DO NOTHING`,
      [tenantId, correlationId, name, sha256, content],
    );
    const stored = await this.getArtifact(tenantId, correlationId, name);
    if (!stored || hash(stored) !== sha256) throw new Error('Conflicting immutable executor evidence');
    return sha256;
  }

  async getArtifact(tenantId: string, correlationId: string, name: string): Promise<Buffer | null> {
    uuid.parse(tenantId);
    uuid.parse(correlationId);
    const result = await this.pool.query(
      `SELECT content, content_sha256 FROM executor_persistence.artifacts
       WHERE tenant_id = $1 AND correlation_id = $2 AND name = $3`,
      [tenantId, correlationId, name],
    );
    if (!result.rows.length) return null;
    const row = result.rows[0];
    if (!Buffer.isBuffer(row.content) || hash(row.content) !== row.content_sha256) {
      throw new Error('Executor evidence integrity verification failed');
    }
    return row.content;
  }
}

export function executorPoolConfig(env: NodeJS.ProcessEnv): PoolConfig {
  const connectionString = env['EXECUTOR_PG_CONNECTION_STRING'] ?? env['KORENET_PG_CONNECTION_STRING'];
  if (!connectionString) throw new Error('Executor PostgreSQL connection is required');
  let url: URL;
  try { url = new URL(connectionString); } catch { throw new Error('Invalid executor PostgreSQL connection configuration'); }
  let database: string;
  try { database = decodeURIComponent(url.pathname.slice(1)); }
  catch { throw new Error('Invalid executor PostgreSQL database encoding'); }
  const expectedDatabase = env['EXECUTOR_PG_DATABASE'] ?? database;
  const queryEntries = [...url.searchParams.entries()];
  const safeTlsParameter = queryEntries.length === 0 || (queryEntries.length === 1
    && queryEntries[0][0] === 'sslmode' && ['require', 'verify-ca', 'verify-full'].includes(queryEntries[0][1]));
  if (!['postgres:', 'postgresql:'].includes(url.protocol) || !url.hostname || !url.username
    || !safeTlsParameter || url.hash || !database || database.includes('/') || database.includes('\u0000')
    || database !== expectedDatabase) {
    throw new Error('Executor connection must name the expected database and must not weaken TLS or override connection options');
  }
  return {
    host: url.hostname, port: url.port ? Number(url.port) : 5432, database: expectedDatabase,
    user: decodeURIComponent(url.username), password: decodeURIComponent(url.password),
    ssl: { rejectUnauthorized: true, ...(env['EXECUTOR_PG_CA_PEM'] ? { ca: env['EXECUTOR_PG_CA_PEM'] } : {}) },
    max: 4, connectionTimeoutMillis: 5000, statement_timeout: 10000,
    options: '-c synchronous_commit=on',
    application_name: 'korenet-runbook-executor',
  };
}

export type ExecutorStore = ExecutorPersistence | import('./executorSqlServerPersistence').ExecutorSqlServerPersistence;

export type ExecutorStoreProvider = 'postgres' | 'sqlserver';

export function executorStoreProvider(env: NodeJS.ProcessEnv): ExecutorStoreProvider {
  const connectionString = (env['EXECUTOR_PG_CONNECTION_STRING'] ?? env['KORENET_PG_CONNECTION_STRING'] ?? '').trim();
  if (/^postgres(ql)?:\/\//i.test(connectionString)) return 'postgres';
  if (/(^|;)\s*(Server|Data Source)\s*=/i.test(connectionString)) return 'sqlserver';
  throw new Error('Executor database connection must be a postgres:// URI or an ADO.NET sqlserver connection string');
}

function parseAdoConnectionString(connectionString: string): Record<string, string> {
  const parts: Record<string, string> = {};
  for (const segment of connectionString.split(';')) {
    const trimmed = segment.trim();
    if (!trimmed) continue;
    const eq = trimmed.indexOf('=');
    if (eq <= 0) continue;
    parts[trimmed.slice(0, eq).trim().toLowerCase()] = trimmed.slice(eq + 1).trim();
  }
  return parts;
}

async function createSqlServerPersistence(env: NodeJS.ProcessEnv, onIdleError: () => void): Promise<import('./executorSqlServerPersistence').ExecutorSqlServerPersistence> {
  const connectionString = env['EXECUTOR_PG_CONNECTION_STRING'] ?? env['KORENET_PG_CONNECTION_STRING'] ?? '';
  const parts = parseAdoConnectionString(connectionString);
  const serverPart = parts['server'] ?? parts['data source'] ?? '';
  const serverMatch = /^tcp:([^,]+)(?:,(\d+))?$/i.exec(serverPart) ?? /^([^,]+)(?:,(\d+))?$/.exec(serverPart);
  const database = parts['database'] ?? parts['initial catalog'] ?? '';
  const user = parts['user id'] ?? parts['uid'] ?? '';
  const password = parts['password'] ?? parts['pwd'] ?? '';
  const authentication = (parts['authentication'] ?? '').trim().toLowerCase();
  if (!serverMatch?.[1] || !database) {
    throw new Error('Executor sqlserver connection must name server and database');
  }
  const expectedDatabase = env['EXECUTOR_PG_DATABASE'] ?? database;
  if (database !== expectedDatabase) {
    throw new Error('Executor connection must name the expected database');
  }
  const { default: sql } = await import('mssql');
  const { ExecutorSqlServerPersistence } = await import('./executorSqlServerPersistence');
  const baseConfig = {
    server: serverMatch[1],
    port: serverMatch[2] ? Number(serverMatch[2]) : 1433,
    database: expectedDatabase,
    options: { encrypt: true, trustServerCertificate: false, enableArithAbort: true },
    pool: { max: 4, min: 0, idleTimeoutMillis: 30000 },
    connectionTimeout: 5000,
    requestTimeout: 10000,
  };
  let poolConfig: import('mssql').config;
  if (authentication === 'active directory service principal') {
    if (!user || !password) throw new Error('Executor sqlserver service principal auth requires user id and password');
    poolConfig = {
      ...baseConfig,
      authentication: {
        type: 'azure-active-directory-service-principal-secret',
        options: {
          clientId: user,
          clientSecret: password,
          tenantId: parts['tenant id'] ?? env['EXECUTOR_TENANT_ID'] ?? '',
        },
      },
    };
  } else if (authentication === 'active directory managed identity' || authentication === 'active directory msi'
    || authentication === 'active directory default' || authentication === 'active directory workload identity') {
    poolConfig = {
      ...baseConfig,
      authentication: {
        type: 'azure-active-directory-default',
        options: user ? { clientId: user } : {},
      },
    };
  } else {
    if (!user || !password) {
      throw new Error('Executor sqlserver connection must name server, database and credentials');
    }
    poolConfig = { ...baseConfig, user, password };
  }
  const pool = new sql.ConnectionPool(poolConfig);
  pool.on('error', onIdleError);
  await pool.connect();
  return new ExecutorSqlServerPersistence(pool, expectedDatabase);
}

let sqlServerPersistencePromise: Promise<import('./executorSqlServerPersistence').ExecutorSqlServerPersistence> | undefined;

export function createExecutorPersistence(env: NodeJS.ProcessEnv, onIdleError: () => void): ExecutorStore {
  if (executorStoreProvider(env) === 'sqlserver') {
    sqlServerPersistencePromise ??= createSqlServerPersistence(env, onIdleError);
    return new Proxy({} as import('./executorSqlServerPersistence').ExecutorSqlServerPersistence, {
      get(_target, prop) {
        if (prop === 'database') {
          const parts = parseAdoConnectionString(env['EXECUTOR_PG_CONNECTION_STRING'] ?? env['KORENET_PG_CONNECTION_STRING'] ?? '');
          return parts['database'] ?? parts['initial catalog'];
        }
        return async (...args: unknown[]) => {
          const store = await sqlServerPersistencePromise;
          const member = (store as unknown as Record<string | symbol, unknown>)[prop];
          return typeof member === 'function' ? (member as (...a: unknown[]) => unknown).apply(store, args) : member;
        };
      },
    });
  }
  const config = executorPoolConfig(env);
  const pool = new Pool(config);
  pool.on('error', onIdleError);
  return new ExecutorPersistence(pool, config.database!);
}