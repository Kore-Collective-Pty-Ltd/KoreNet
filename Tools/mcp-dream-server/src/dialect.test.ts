import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * Static dialect guard for the pg -> Azure SQL port: the server source must not
 * carry PostgreSQL driver imports, placeholders, casts or syntax that Azure SQL
 * would reject at runtime (there is no live database in unit tests).
 */
const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');

const FORBIDDEN: Array<[string, RegExp]> = [
  ['pg driver import', /from ['"]pg['"]/],
  ['$n placeholder', /\$\d+\b/],
  ['PostgreSQL :: cast', /::(vector|jsonb|json|text|bigint|numeric|interval|uuid)\b/],
  ['LIMIT clause', /\bLIMIT\s+(\$|@|\d)/i],
  ['RETURNING clause', /\bRETURNING\b/],
  ['now()', /(?<![.\w])now\(\)/i],
  ['ILIKE', /\bILIKE\b/i],
  ['pgvector operator', /<=>|<->|<#>/],
  ['FOR UPDATE', /\bFOR UPDATE\b/],
  ['READ ONLY transaction', /TRANSACTION READ ONLY/],
  ['set_config', /\bset_config\b/],
  ['pg_catalog', /\bpg_(attribute|class|namespace|type|catalog)\b/],
  ['PG env var', /\bPG(HOST|PORT|DATABASE|USER|PASSWORD)\b/],
  ['GREATEST/LEAST on untyped literal', /\b(GREATEST|LEAST)\(\s*[01]\s*,/],
  ['double-quoted identifier', /`[^`]*"\$\{[A-Za-z]+\}"\."\$\{/],
];

describe('index.ts Azure SQL dialect', () => {
  it.each(FORBIDDEN)('contains no %s', (_label, pattern) => {
    expect(source).not.toMatch(pattern);
  });

  it('uses mssql-backed SqlDb and SYSUTCDATETIME()', () => {
    expect(source).toMatch(/from '\.\/sqlDb\.js'/);
    expect(source).toMatch(/SYSUTCDATETIME\(\)|db\.runReadOnly/);
  });
});
