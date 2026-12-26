import { EventEmitter } from 'node:events';
import sql from 'mssql';
export { sql };
export type { config as SqlConfig } from 'mssql';
export interface QueryResultRow {
    [column: string]: unknown;
}
export interface QueryResult<R extends QueryResultRow = QueryResultRow> {
    rows: R[];
    rowCount: number;
}
export interface QueryConfig {
    text: string;
    values?: readonly unknown[];
}
/**
 * Accepts a `mssql` connection config plus the small set of pg-style field
 * names the reviewed callers use (`host`, `ssl`, `max`,
 * `connectionTimeoutMillis`, `query_timeout`, `statement_timeout`,
 * `application_name`), normalized into `sql.config` by `toMssqlConfig`.
 */
export interface PoolConfig extends Omit<sql.config, 'server'> {
    server?: string;
    connectionString?: string;
    host?: string;
    port?: number;
    database?: string;
    user?: string;
    password?: string;
    ssl?: boolean | {
        rejectUnauthorized?: boolean;
    };
    max?: number;
    connectionTimeoutMillis?: number;
    query_timeout?: number;
    statement_timeout?: number;
    application_name?: string;
}
export type ClientConfig = PoolConfig;
export interface PoolClient {
    query<R extends QueryResultRow = QueryResultRow>(queryTextOrConfig: string | QueryConfig, values?: readonly unknown[]): Promise<QueryResult<R>>;
    release(destroy?: boolean | Error): void;
}
export declare class Pool extends EventEmitter {
    /** The configuration this pool was constructed with (pg-parity surface). */
    readonly options: PoolConfig;
    private readonly inner;
    private connecting?;
    constructor(config?: PoolConfig);
    private ensureConnected;
    connect(): Promise<PoolClient>;
    query<R extends QueryResultRow = QueryResultRow>(queryTextOrConfig: string | QueryConfig, values?: readonly unknown[]): Promise<QueryResult<R>>;
    end(): Promise<void>;
}
export declare class Client {
    private readonly pool;
    private client?;
    constructor(config?: ClientConfig);
    connect(): Promise<PoolClient>;
    query<R extends QueryResultRow = QueryResultRow>(queryTextOrConfig: string | QueryConfig, values?: readonly unknown[]): Promise<QueryResult<R>>;
    end(): Promise<void>;
}
/**
 * Parses an ADO.NET-style SQL Server connection string
 * (`Server=tcp:host,1433;Database=db;User Id=u;Password=p;Encrypt=True;...`)
 * into the fields the runbooks bind against.
 */
export interface AdoConnectionParts {
    server: string;
    port: number | null;
    database: string;
    user: string | null;
    password: string | null;
}
export declare function parseAdoConnectionString(raw: string): AdoConnectionParts;
declare const _default: {
    Pool: typeof Pool;
    Client: typeof Client;
};
export default _default;
//# sourceMappingURL=sqlFacade.d.ts.map