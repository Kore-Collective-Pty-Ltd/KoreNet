const { test } = require('node:test');
const assert = require('node:assert/strict');
const { observeTarget } = require('./observe-target.cjs');
const tenant = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';

test('empty observed sessions/locks never become a freeze attestation and all queries are read-only', async () => {
  const queries = [];
  const report = await observeTarget(async (query, tenantId) => {
    queries.push(query);
    assert.match(query.trim(), /^SELECT /);
    if (query.includes('SERVERPROPERTY')) return [{ database_name: 'KoreNetProd', server_name: 'korenet-sql-san-prod', session_visibility: 1 }];
    if (query.includes('@tenantId')) assert.equal(tenantId, tenant);
    return query.includes('tenant_rows') && !query.includes('GROUP BY') ? [{ tenant_rows: 0 }] : [];
  }, tenant);
  assert.equal(report.freezeVerified, false);
  assert.equal(report.status, 'OBSERVATION_ONLY');
  assert.equal(report.tables.length, 5);
  assert.deepEqual(report.sessions, []);
  assert.deepEqual(report.executorLocks, []);
  assert.equal(queries.some(query => query.includes('WHERE tenant_id = @tenantId')), true);
});
test('missing session visibility is unknown rather than zero writers', async () => {
  const report = await observeTarget(async query => query.includes('SERVERPROPERTY')
    ? [{ database_name: 'KoreNetProd', server_name: 'korenet-sql-san-prod', session_visibility: 0 }]
    : query.includes('tenant_rows') ? [{ tenant_rows: 1 }] : [], tenant);
  assert.equal(report.sessions, null);
  assert.equal(report.executorLocks, null);
  assert.equal(report.freezeVerified, false);
});
test('different actual database identity aborts before collecting evidence', async () => {
  await assert.rejects(observeTarget(async () => [{ database_name: 'different', server_name: 'korenet-sql-san-prod' }], tenant), /IDENTITY_MISMATCH/);
});