const { test } = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const path = require('node:path');

test('read-only compiled catalog starts with no migration configuration or evidence', () => {
  const env = { ...process.env };
  for (const name of Object.keys(env)) if (/^(EXECUTOR_|KORENET_|PNR_|SERVICEBUS_|TEAMS_)/.test(name)) delete env[name];
  const text = execFileSync(process.execPath, [path.join(__dirname, 'invoke.cjs'), '--catalog'],
    { cwd: path.resolve(__dirname, '..'), env, encoding: 'utf8', timeout: 20000 });
  const catalog = JSON.parse(text);
  assert.equal(catalog.runbooks[0].runbookId, 'RB-EXECUTOR-HISTORY-SQL-COPY-001');
  assert.equal(catalog.runbooks[0].registered, true);
  assert.equal(catalog.runbooks[0].executable, false);
  assert.equal(catalog.runbooks[0].readiness, 'NOT_EVALUATED');
});