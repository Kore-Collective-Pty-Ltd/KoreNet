"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.Client = exports.Pool = exports.sql = void 0;
exports.parseAdoConnectionString = parseAdoConnectionString;
// ---------------------------------------------------------------------------
// pg-compatible facade backed by `mssql` (Azure SQL / SQL Server).
//
// The runbook orchestration code was reviewed against a PostgreSQL-style
// client contract: Pool/Client objects whose `query(text, values)` resolves to
// `{ rows, rowCount }`, with `$n` positional parameters and BEGIN / COMMIT /
// ROLLBACK transaction sentinels. This facade preserves that call shape so the
// reviewed transaction orchestration, evidence ordering and failure handling
// stay identical, while every statement executes through a real
// `mssql.ConnectionPool` against Azure SQL.
//
// Only the *wire contract* is compatible. All PostgreSQL dialect in callers
// (to_regclass, pg_advisory_xact_lock, jsonb, ON CONFLICT, LIMIT,
// current_setting, ...) must be rewritten to T-SQL at the call site.
// ---------------------------------------------------------------------------
const node_events_1 = require("node:events");
const mssql_1 = __importDefault(require("mssql"));
exports.sql = mssql_1.default;
const TX_BEGIN = '__facade_tx_begin__';
const TX_COMMIT = '__facade_tx_commit__';
const TX_ROLLBACK = '__facade_tx_rollback__';
function beginIsolation(text) {
    if (/REPEATABLE\s+READ/i.test(text))
        return mssql_1.default.ISOLATION_LEVEL.REPEATABLE_READ;
    if (/SERIALIZABLE/i.test(text))
        return mssql_1.default.ISOLATION_LEVEL.SERIALIZABLE;
    if (/SNAPSHOT/i.test(text))
        return mssql_1.default.ISOLATION_LEVEL.SNAPSHOT;
    if (/READ\s+UNCOMMITTED/i.test(text))
        return mssql_1.default.ISOLATION_LEVEL.READ_UNCOMMITTED;
    return mssql_1.default.ISOLATION_LEVEL.READ_COMMITTED;
}
/**
 * Translates the reviewed call-site SQL to T-SQL.
 * - `$n` positional parameters -> `@pn` (values bind via `request.input`).
 * - A *bare* BEGIN / COMMIT / ROLLBACK statement (no other statements in the
 *   batch) becomes a transaction sentinel handled through `sql.Transaction`.
 * - SAVEPOINT / ROLLBACK TO SAVEPOINT map to SAVE TRANSACTION /
 *   ROLLBACK TRANSACTION <name>.
 * - pg-only session statements (`SET LOCAL`, `SELECT set_config(...)`) degrade
 *   to a no-op returning an empty result; callers that relied on them must
 *   express the intent in T-SQL instead.
 * Anything containing a `;` or more text is left alone, so a multi-statement
 * migration script (with its own BEGIN/COMMIT TRANSACTION) passes through.
 */
function translateSql(text) {
    const trimmed = text.trim();
    if (/^BEGIN\b[^;]*$/i.test(trimmed))
        return TX_BEGIN;
    if (/^COMMIT\b[^;]*$/i.test(trimmed))
        return TX_COMMIT;
    const rollbackTo = /^ROLLBACK\s+TO\s+(?:SAVEPOINT\s+)?([A-Za-z_][A-Za-z0-9_$#]*)\s*;?$/i.exec(trimmed);
    if (rollbackTo)
        return `ROLLBACK TRANSACTION ${rollbackTo[1]}`;
    if (/^ROLLBACK\b[^;]*$/i.test(trimmed))
        return TX_ROLLBACK;
    const savepoint = /^SAVEPOINT\s+([A-Za-z_][A-Za-z0-9_$#]*)\s*;?$/i.exec(trimmed);
    if (savepoint)
        return `SAVE TRANSACTION ${savepoint[1]}`;
    if (/^SET\s+LOCAL\b/i.test(trimmed))
        return 'SELECT 1 WHERE 1 = 0';
    if (/^SELECT\s+set_config\s*\(/i.test(trimmed))
        return 'SELECT 1 WHERE 1 = 0';
    return trimmed.replace(/\$(\d+)/g, '@p$1');
}
const SQL_SERVER_TO_PG_ERROR = {
    2601: '23505', // duplicate key row (unique index)
    2627: '23505', // primary/unique constraint
    547: '23514', // CHECK / FK constraint conflict
    1205: '40P01', // deadlock victim
    1222: '55P03', // lock request timeout
    49956: '42704', // object does not exist (Azure SQL)
};
/** Normalizes the mssql error number onto the pg-style `code` field callers branch on. */
function compatError(error) {
    if (error && typeof error === 'object') {
        const numbered = error;
        if (typeof numbered.number === 'number') {
            if (numbered.number >= 50000 && numbered.number <= 59999) {
                numbered.code = String(numbered.number); // THROW raises >= 50000
            }
            else {
                const mapped = SQL_SERVER_TO_PG_ERROR[numbered.number];
                if (mapped)
                    numbered.code = mapped;
            }
        }
    }
    return error;
}
function bindParameters(request, values) {
    values?.forEach((value, index) => {
        const name = `p${index + 1}`;
        if (value === null || value === undefined) {
            request.input(name, mssql_1.default.NVarChar(mssql_1.default.MAX), null);
        }
        else if (typeof value === 'bigint') {
            request.input(name, mssql_1.default.BigInt, value.toString());
        }
        else if (typeof value === 'number' && Number.isInteger(value)) {
            request.input(name, Math.abs(value) <= 2147483647 ? mssql_1.default.Int : mssql_1.default.BigInt, value);
        }
        else if (typeof value === 'number') {
            request.input(name, mssql_1.default.Float, value);
        }
        else if (typeof value === 'boolean') {
            request.input(name, mssql_1.default.Bit, value);
        }
        else if (value instanceof Date) {
            request.input(name, mssql_1.default.DateTime2, value);
        }
        else if (Buffer.isBuffer(value)) {
            request.input(name, mssql_1.default.VarBinary(mssql_1.default.MAX), value);
        }
        else if (typeof value === 'object') {
            request.input(name, mssql_1.default.NVarChar(mssql_1.default.MAX), JSON.stringify(value));
        }
        else {
            request.input(name, mssql_1.default.NVarChar(mssql_1.default.MAX), String(value));
        }
    });
}
function toMssqlConfig(config) {
    const { connectionString, host, ssl, max, connectionTimeoutMillis, query_timeout, statement_timeout, application_name, ...rest } = config;
    if (connectionString) {
        return {
            server: rest.server ?? host ?? '',
            connectionString,
            pool: { max: max ?? 10 },
            connectionTimeout: connectionTimeoutMillis,
            requestTimeout: query_timeout ?? statement_timeout,
        };
    }
    const mssqlConfig = {
        ...rest,
        server: rest.server ?? host ?? '',
        options: {
            encrypt: true,
            trustServerCertificate: false,
            ...(rest.options ?? {}),
            ...(application_name ? { appName: application_name } : {}),
        },
        pool: { ...(rest.pool ?? {}), ...(max !== undefined ? { max } : {}) },
    };
    if (ssl === false) {
        mssqlConfig.options.encrypt = false;
        mssqlConfig.options.trustServerCertificate = true;
    }
    else if (ssl && typeof ssl === 'object' && ssl.rejectUnauthorized === false) {
        mssqlConfig.options.trustServerCertificate = true;
    }
    if (connectionTimeoutMillis !== undefined)
        mssqlConfig.connectionTimeout = connectionTimeoutMillis;
    const requestTimeout = query_timeout ?? statement_timeout;
    if (requestTimeout !== undefined)
        mssqlConfig.requestTimeout = requestTimeout;
    return mssqlConfig;
}
class FacadePoolClient {
    pool;
    tx;
    constructor(pool) {
        this.pool = pool;
    }
    async query(queryTextOrConfig, values) {
        const text = typeof queryTextOrConfig === 'string' ? queryTextOrConfig : queryTextOrConfig.text;
        const bound = (typeof queryTextOrConfig === 'string' ? values : queryTextOrConfig.values);
        const translated = translateSql(text);
        if (translated === TX_BEGIN) {
            if (!this.tx) {
                this.tx = new mssql_1.default.Transaction(this.pool);
                await this.tx.begin(beginIsolation(text));
            }
            return { rows: [], rowCount: 0 };
        }
        if (translated === TX_COMMIT || translated === TX_ROLLBACK) {
            const tx = this.tx;
            this.tx = undefined;
            if (tx) {
                if (translated === TX_COMMIT)
                    await tx.commit();
                else
                    await tx.rollback();
            }
            return { rows: [], rowCount: 0 };
        }
        const request = this.tx ? new mssql_1.default.Request(this.tx) : new mssql_1.default.Request(this.pool);
        bindParameters(request, bound);
        try {
            // request.batch splits on GO batch separators; use it when the caller
            // hands us a full DDL script, request.query for parameter batches.
            const hasGo = /^GO\s*$/im.test(translated);
            const result = hasGo
                ? await request.batch(translated)
                : await request.query(translated);
            const rows = (result.recordset ?? []);
            return { rows, rowCount: result.recordset?.length ?? result.rowsAffected?.[0] ?? 0 };
        }
        catch (error) {
            throw compatError(error);
        }
    }
    release(_destroy) {
        if (this.tx) {
            const tx = this.tx;
            this.tx = undefined;
            // pg semantics: a client released mid-transaction rolls back.
            void tx.rollback().catch(() => undefined);
        }
    }
}
class Pool extends node_events_1.EventEmitter {
    /** The configuration this pool was constructed with (pg-parity surface). */
    options;
    inner;
    connecting;
    constructor(config = {}) {
        super();
        this.options = config;
        this.inner = new mssql_1.default.ConnectionPool(toMssqlConfig(config));
        this.inner.on('error', (error) => {
            this.emit('error', error);
        });
    }
    ensureConnected() {
        this.connecting ??= this.inner.connect();
        return this.connecting;
    }
    async connect() {
        const pool = await this.ensureConnected();
        return new FacadePoolClient(pool);
    }
    async query(queryTextOrConfig, values) {
        const client = await this.connect();
        try {
            return await client.query(queryTextOrConfig, values);
        }
        finally {
            client.release();
        }
    }
    async end() {
        await this.inner.close();
        this.connecting = undefined;
    }
}
exports.Pool = Pool;
class Client {
    pool;
    client;
    constructor(config = {}) {
        this.pool = new Pool({ ...config, max: 1 });
    }
    async connect() {
        this.client ??= await this.pool.connect();
        return this.client;
    }
    query(queryTextOrConfig, values) {
        if (!this.client) {
            throw new Error('Client is not connected');
        }
        return this.client.query(queryTextOrConfig, values);
    }
    async end() {
        this.client?.release();
        await this.pool.end();
        this.client = undefined;
    }
}
exports.Client = Client;
function parseAdoConnectionString(raw) {
    const entries = new Map();
    for (const part of raw.split(';')) {
        const eq = part.indexOf('=');
        if (eq === -1)
            continue;
        entries.set(part.slice(0, eq).trim().toLowerCase(), part.slice(eq + 1).trim());
    }
    const serverValue = entries.get('server') ?? entries.get('data source')
        ?? entries.get('address') ?? entries.get('addr') ?? '';
    const [rawHost, rawPort] = serverValue.replace(/^tcp:/i, '').split(',');
    return {
        server: rawHost ?? '',
        port: rawPort !== undefined && rawPort !== '' ? Number(rawPort) : null,
        database: entries.get('database') ?? entries.get('initial catalog') ?? '',
        user: entries.get('user id') ?? entries.get('uid') ?? null,
        password: entries.get('password') ?? entries.get('pwd') ?? null,
    };
}
exports.default = { Pool, Client };
//# sourceMappingURL=sqlFacade.js.map