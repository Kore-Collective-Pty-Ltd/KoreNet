import type { PoolConfig } from 'pg';

type ConnectionFields = Record<string, string>;

const KEY_ALIASES: Record<string, string> = {
  server: 'host',
  'data source': 'host',
  host: 'host',
  port: 'port',
  database: 'database',
  'initial catalog': 'database',
  username: 'user',
  'user id': 'user',
  user: 'user',
  password: 'password',
  pwd: 'password',
  'ssl mode': 'sslMode',
  sslmode: 'sslMode',
  'trust server certificate': 'trustServerCertificate',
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
  if (braceDepth !== 0) throw new Error('PostgreSQL connection string has unbalanced braces');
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
    if (separator <= 0) throw new Error('PostgreSQL connection string contains a malformed field');
    const rawKey = field.slice(0, separator).trim().toLowerCase();
    const key = KEY_ALIASES[rawKey];
    if (!key) continue;
    output[key] = unwrapValue(field.slice(separator + 1));
  }
  return output;
}

function parseBoolean(value: string | undefined, defaultValue: boolean): boolean {
  if (value === undefined) return defaultValue;
  if (/^(true|yes|1)$/i.test(value)) return true;
  if (/^(false|no|0)$/i.test(value)) return false;
  throw new Error('Trust Server Certificate must be a boolean value');
}

export function connectionConfigFromString(input: string): PoolConfig {
  const value = input.trim();
  if (!value) throw new Error('PostgreSQL connection string is empty');
  if (/^postgres(?:ql)?:\/\//i.test(value)) return { connectionString: value };

  const fields = parseAdoFields(value);
  const missing = ['host', 'database', 'user'].filter((key) => !fields[key]);
  if (missing.length > 0) {
    throw new Error(`PostgreSQL connection string is missing required fields: ${missing.join(', ')}`);
  }

  const port = fields.port === undefined ? 5432 : Number.parseInt(fields.port, 10);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error('PostgreSQL connection string port must be an integer from 1 to 65535');
  }

  const sslMode = (fields.sslMode ?? 'require').toLowerCase();
  const sslDisabled = sslMode === 'disable';
  const trustServerCertificate = parseBoolean(fields.trustServerCertificate, false);

  return {
    host: fields.host,
    port,
    database: fields.database,
    user: fields.user,
    password: fields.password,
    ssl: sslDisabled ? false : { rejectUnauthorized: !trustServerCertificate },
  };
}
