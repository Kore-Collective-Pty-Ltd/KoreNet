const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const { test } = require('node:test');

process.env.DATABASE_URL = 'mssql://fixture:local-only@127.0.0.1:1433/model_test';
const models = require('../src/models');

test('SQL Server model serializes nested JSON without connecting', () => {
  assert.equal(models.sequelize.getDialect(), 'mssql');
  const value = { rules: [{ passed: false }], score: 0, message: 'fixture' };
  const row = models.ComplianceCheck.build({ address: 'fixture', amount: 1, checkResults: value });
  assert.deepEqual(row.checkResults, value);
  assert.equal(row.getDataValue('checkResults'), JSON.stringify(value));
  row.checkResults = null;
  assert.equal(row.checkResults, null);
  assert.equal(models.ComplianceCheck.build().checkResults, null);
  const attributes = models.sequelize.getQueryInterface().queryGenerator.attributesToSQL(models.ComplianceCheck.rawAttributes);
  assert.match(attributes.checkResults, /NVARCHAR\(MAX\)/i);
});

test('unsupported database URLs fail without exposing credentials', () => {
  const result = spawnSync(process.execPath, ['-e', `require(${JSON.stringify(path.resolve(__dirname, '../src/models'))})`], {
    encoding: 'utf8',
    env: { NODE_PATH: process.env.NODE_PATH || '', DATABASE_URL: 'unsupported://fixture:should-not-leak@invalid/database' },
  });
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /must use the SQL Server dialect/);
  assert.doesNotMatch(result.stderr, /should-not-leak/);
});
