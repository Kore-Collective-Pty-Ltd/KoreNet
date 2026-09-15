import { createHash } from 'node:crypto';
import { buildTeamsRestoreEvidence, BackupEvidenceDependencies, REQUIRED_TABLES } from './teamsReviewBackupEvidence';

const sourceHost = 'korenetprog.postgres.database.azure.com';
const restoredHost = 'korenetprog-restore-check.postgres.database.azure.com';
const sourceSha = 'c'.repeat(40);

function fixture(overrides: { database?: string; missingTable?: string } = {}) {
  const statements: string[] = [];
  const query = jest.fn(async (sql: string, values?: unknown[]) => {
    statements.push(sql);
    if (sql.includes('current_database()')) return { rows: [{ database: overrides.database ?? 'korenet_fabric', remote: true }] };
    if (sql.includes('to_regclass')) return { rows: [{ present: (values?.[0] as string) !== overrides.missingTable }] };
    if (sql.includes('count(*)')) return { rows: [{ rows: 7 }] };
    return { rows: [] };
  });
  const dependencies: BackupEvidenceDependencies = {
    database: () => ({ connect: async () => undefined, query, end: async () => undefined }),
    now: () => new Date('2026-09-15T08:00:00.000Z'),
  };
  return { dependencies, query, statements };
}

const request = { sourceHost, restoredHost, sourceSha, evidenceId: 'restore-check-20260915' };

test('verified restore produces evidence matching the release schema and its checksum', async () => {
  const context = fixture();
  const result = await buildTeamsRestoreEvidence(request, context.dependencies);

  expect(result.evidence).toEqual({ database: 'korenet_fabric', host: sourceHost, restoreVerified: true,
    verifiedAtUtc: '2026-09-15T08:00:00.000Z', sourceSha, evidenceId: 'restore-check-20260915' });
  expect(result.sha256).toBe(createHash('sha256').update(result.serialized, 'utf8').digest('hex'));
  expect(result.tableCounts).toEqual(Object.fromEntries(REQUIRED_TABLES.map(table => [table, 7])));
  expect(context.statements).toContain('BEGIN READ ONLY');
  expect(context.statements.some(sql => /insert|update|delete|drop|alter/i.test(sql))).toBe(false);
});

test.each([
  ['the restored host is the production server', { ...request, restoredHost: sourceHost }, {}],
  ['the evidence id is malformed', { ...request, evidenceId: 'bad id' }, {}],
  ['the source commit is not a full sha', { ...request, sourceSha: 'abc' }, {}],
])('refuses evidence when %s', async (_label, invalid, overrides) => {
  await expect(buildTeamsRestoreEvidence(invalid, fixture(overrides).dependencies)).rejects.toThrow();
});

test.each([
  ['the restored database is not korenet_fabric', { database: 'postgres' }],
  ['a required Teams table is absent', { missingTable: 'teams.teams_audit_log' }],
])('refuses evidence when %s', async (_label, overrides) => {
  await expect(buildTeamsRestoreEvidence(request, fixture(overrides).dependencies)).rejects.toThrow();
});
