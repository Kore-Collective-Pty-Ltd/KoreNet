import type { config as SqlConfig } from 'mssql';

/**
 * Azure SQL connection configuration for the KoreNet brain-layer MCP servers.
 *
 * Accepts the ADO.NET connection-string format stored in Key Vault
 * (`Server=tcp:<host>,1433;Database=<db>;...`) and translates it into a
 * tedious/mssql config. tedious does not understand the `Authentication=Active
 * Directory ...` keyword, so it is mapped onto an explicit `authentication`
 * entry (mirrors Tools/mcp-sql-server):
 *   - Active Directory Service Principal: User Id = clientId, Password = clientSecret
 *   - Active Directory Default / Managed Identity / MSI / Workload Identity:
 *     DefaultAzureCredential (tedious `azure-active-directory-default`)
 *   - No Authentication keyword: SQL authentication (User Id + Password).
 *
 * Retired PostgreSQL URIs are rejected fail-closed. Error messages never echo
 * secret values.
 */

type ConnectionFields = Record<string, string>;

export interface SqlConnectionOptions {
  /** Reported to Azure SQL as the application name. */
  appName: string;
  /** Per-request (statement) timeout and connect timeout, in ms. */
  requestTimeoutMs: number;
  /** Maximum pool size. */
  poolMax: number;
  /** Entra tenant, required only for Active Directory Service Principal auth. */
  tenantId?: string;
}

export interface WorkloadIdentityTarget {
  server: string;
  port?: number;
  database: string;
  user?: string;
}

const KEY_ALIASES: Record<string, string> = {
  server: 'server',
  'data source': 'server',
  addr: 'server',
  address: 'server',
  'network address': 'server',
  database: 'database',
  'initial catalog': 'database',
  'user id': 'user',
  uid: 'user',
  user: 'user',
  username: 'user',
  password: 'password',
  pwd: 'password',
  encrypt: 'encrypt',
  trustservercertificate: 'trustServerCertificate',
  'trust server certificate': 'trustServerCertificate',
  authentication: 'authentication',
};

function splitFields(input: string): string[] {
  const fields: string[] = [];
  let current = '';
  let braceDepth = 0;
  for (const char of input) {
    if (char === '{') braceDepth += 1;
    if (char === '}' && braceDepth > 0) braceDepth -= 1;
    if (char === ';' && braceDepth === 0) {
      if (current.trim()) fields.push(current);
      current = '';
    } else {
      current += char;
    }
  }
  if (current.trim()) fields.push(current);
  if (braceDepth !== 0) throw new Error('Azure SQL connection string has unbalanced braces');
  return fields;
}

function unwrapValue(value: string): string {
  const trimmed = value.trim();
  if (trimmed.startsWith('{') && trimmed.endsWith('}')) {
    return trimmed.slice(1, -1).replace(/}}/g, '}');
  }
  return trimmed;
}

function parseAdoFields(input: string): ConnectionFields {
  const output: ConnectionFields = {};
  for (const field of splitFields(input)) {
    const separator = field.indexOf('=');
    if (separator <= 0) throw new Error('Azure SQL connection string contains a malformed field');
    const rawKey = field.slice(0, separator).trim().toLowerCase();
    const key = KEY_ALIASES[rawKey];
    if (!key) continue;
    output[key] = unwrapValue(field.slice(separator + 1));
  }
  return output;
}

function parseBoolean(name: string, value: string | undefined, defaultValue: boolean): boolean {
  if (value === undefined || value === '') return defaultValue;
  if (/^(true|yes|1|mandatory|strict)$/i.test(value)) return true;
  if (/^(false|no|0|optional)$/i.test(value)) return false;
  throw new Error(`${name} must be a boolean value`);
}

function parseServer(raw: string): { server: string; port: number } {
  const withoutProtocol = raw.trim().replace(/^tcp:/i, '');
  const [host, portText] = withoutProtocol.split(',');
  const server = (host ?? '').trim();
  if (!server) throw new Error('Azure SQL connection string is missing required fields: server');
  const port = portText === undefined || portText.trim() === '' ? 1433 : Number.parseInt(portText.trim(), 10);
  if (!Number.isInteger(port) || port < 1 || port > 65535 || (portText !== undefined && !/^\s*\d+\s*$/.test(portText))) {
    throw new Error('Azure SQL connection string port must be an integer from 1 to 65535');
  }
  return { server, port };
}

function baseOptions(opts: SqlConnectionOptions, encrypt: boolean, trustServerCertificate: boolean) {
  return {
    encrypt,
    trustServerCertificate,
    appName: opts.appName,
    requestTimeout: opts.requestTimeoutMs,
    connectTimeout: opts.requestTimeoutMs,
  };
}

function poolOptions(opts: SqlConnectionOptions) {
  return { max: opts.poolMax, min: 0, idleTimeoutMillis: 30000 };
}

/** Translate an ADO.NET Azure SQL connection string into an mssql config. */
export function connectionConfigFromString(input: string, opts: SqlConnectionOptions): SqlConfig {
  const value = input.trim();
  if (!value) throw new Error('Azure SQL connection string is empty');
  if (/^postgres(?:ql)?:\/\//i.test(value)) {
    throw new Error('PostgreSQL connection URIs are retired; supply an ADO.NET Azure SQL connection string (Server=tcp:<host>,1433;Database=<db>;...)');
  }

  const fields = parseAdoFields(value);
  const missing = ['server', 'database'].filter((key) => !fields[key]);
  if (missing.length > 0) {
    throw new Error(`Azure SQL connection string is missing required fields: ${missing.join(', ')}`);
  }

  const { server, port } = parseServer(fields['server'] as string);
  const database = fields['database'] as string;
  const encrypt = parseBoolean('Encrypt', fields['encrypt'], true);
  const trustServerCertificate = parseBoolean('TrustServerCertificate', fields['trustServerCertificate'], false);
  const options = baseOptions(opts, encrypt, trustServerCertificate);
  const pool = poolOptions(opts);
  const auth = (fields['authentication'] ?? '').trim().toLowerCase();

  if (auth) {
    if (!auth.startsWith('active directory')) {
      throw new Error(`Unsupported Azure SQL Authentication mode '${fields['authentication']}'`);
    }
    if (auth.includes('service principal')) {
      if (!opts.tenantId) throw new Error('AZURE_TENANT_ID is required for Active Directory Service Principal auth');
      if (!fields['user'] || !fields['password']) {
        throw new Error('Active Directory Service Principal auth requires User Id (client id) and Password (client secret)');
      }
      return {
        server, port, database, pool, options,
        authentication: {
          type: 'azure-active-directory-service-principal-secret',
          options: { clientId: fields['user'], clientSecret: fields['password'], tenantId: opts.tenantId },
        },
      };
    }
    if (auth.includes('password') || auth.includes('interactive') || auth.includes('integrated')) {
      throw new Error(`Unsupported Azure SQL Authentication mode '${fields['authentication']}'; use Active Directory Default / Managed Identity / Service Principal`);
    }
    // Default / Managed Identity / MSI / Workload Identity -> DefaultAzureCredential.
    return {
      server, port, database, pool, options,
      authentication: { type: 'azure-active-directory-default', options: {} },
    };
  }

  if (!fields['user']) {
    throw new Error('Azure SQL connection string is missing required fields: user id (or set Authentication=Active Directory Default)');
  }
  return { server, port, database, pool, options, user: fields['user'], password: fields['password'] };
}

/**
 * Workload Identity (no connection string): tedious `azure-active-directory-default`
 * acquires and refreshes a DefaultAzureCredential token per connection (tokens
 * are short-lived, so a static access-token pool would fail after ~1h).
 */
export function workloadIdentityConfig(target: WorkloadIdentityTarget, opts: SqlConnectionOptions): SqlConfig {
  if (!target.server || !target.database) throw new Error('Workload Identity requires SQL_SERVER and SQL_DATABASE');
  const port = target.port ?? 1433;
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('SQL_PORT must be an integer from 1 to 65535');
  return {
    server: target.server.replace(/^tcp:/i, ''),
    port,
    database: target.database,
    ...(target.user ? { user: target.user } : {}),
    pool: poolOptions(opts),
    options: baseOptions(opts, true, false),
    authentication: { type: 'azure-active-directory-default', options: {} },
  };
}
