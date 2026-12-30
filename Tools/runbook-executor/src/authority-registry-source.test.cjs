const test = require('node:test');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { mkdtempSync, writeFileSync, renameSync, rmSync } = require('node:fs');
const { join } = require('node:path');
const { tmpdir } = require('node:os');
const { readAuthorityRegistrySource } = require('./authority-registry-source.ts');

const sha = value => createHash('sha256').update(value).digest('hex');
const fixture = '[{"authorityId":"fixture-only","enabled":false}]\n';

function project(t, value = fixture) {
  const dir = mkdtempSync(join(tmpdir(), 'authority-registry-test-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const path = join(dir, 'registry.json');
  writeFileSync(path, value);
  return { path, env: {
    KORENET_TRUSTED_AUTHORITY_REGISTRY_FILE: path,
    KORENET_AUTHORITY_REGISTRY_SHA256: sha(value),
    KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON: '[{"authorityId":"legacy-not-trusted"}]',
  }};
}
test('reads exactly the pinned registry bytes without creating authority', t => {
  const { env } = project(t);
  assert.deepEqual(readAuthorityRegistrySource(env), { value: fixture, sha256: sha(fixture) });
});
test('refuses absent, malformed or relative configuration even when legacy env exists', t => {
  const { env } = project(t);
  for (const changes of [
    { KORENET_TRUSTED_AUTHORITY_REGISTRY_FILE: undefined },
    { KORENET_TRUSTED_AUTHORITY_REGISTRY_FILE: 'registry.json' },
    { KORENET_AUTHORITY_REGISTRY_SHA256: undefined },
    { KORENET_AUTHORITY_REGISTRY_SHA256: 'invalid' },
    { KORENET_AUTHORITY_REGISTRY_SHA256: sha(fixture).toUpperCase() },
  ]) assert.throws(() => readAuthorityRegistrySource({ ...env, ...changes }), /SOURCE_NOT_CONFIGURED/);
});
test('refuses a missing projection without falling back', t => {
  const { path, env } = project(t);
  rmSync(path);
  assert.throws(() => readAuthorityRegistrySource(env), /SOURCE_UNAVAILABLE/);
});
test('rejects changed bytes and re-reads atomically replaced projections', t => {
  const { path, env } = project(t);
  assert.equal(readAuthorityRegistrySource(env).value, fixture);
  const next = '[{"authorityId":"rotation-fixture","enabled":false}]';
  writeFileSync(path + '.next', next);
  renameSync(path + '.next', path);
  assert.throws(() => readAuthorityRegistrySource(env), /REVISION_MISMATCH/);
  assert.equal(readAuthorityRegistrySource({ ...env, KORENET_AUTHORITY_REGISTRY_SHA256: sha(next) }).value, next);
});
test('rejects invalid UTF-8, invalid JSON, empty arrays and non-array JSON even with matching hashes', t => {
  for (const value of [Buffer.from([0xff]), 'not json', '[]', '{}', '\ufeff' + fixture]) {
    const { env } = project(t, value);
    assert.throws(() => readAuthorityRegistrySource(env), /SOURCE_INVALID/);
  }
});
