const { test } = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { validateKsscpMemberRows } = require('../dist/ksscpRegistryContract.js');

const row = (overrides = {}) => ({
  institutionId: 'fixture-bank',
  pairingId: 'fixture-pairing',
  name: 'Fixture Bank',
  status: 'ACTIVE',
  ...overrides,
});

test('KSSCP contract: only active rows are projected; valid inactive rows remain non-admitted', () => {
  const active = row({ institutionId: ' fixture-bank ', pairingId: ' fixture-pairing ' });
  const inactive = ['SUSPENDED', 'REVOKED', 'PENDING'].map(status =>
    row({ status, pairingId: 'fixture-' + status }));
  assert.deepEqual(validateKsscpMemberRows([active, ...inactive]), [row()]);
  assert.equal(active.pairingId, ' fixture-pairing ');
  assert.deepEqual(validateKsscpMemberRows([]), []);
});

test('KSSCP contract: duplicate IDs fail closed regardless of status, order or surrounding whitespace', () => {
  for (const status of ['ACTIVE', 'SUSPENDED', 'REVOKED', 'PENDING']) {
    const duplicate = row({ status, pairingId: ' fixture-pairing ', institutionId: 'other-fixture' });
    assert.throws(() => validateKsscpMemberRows([row(), duplicate]), /Duplicate KSSCP member pairingId/);
    assert.throws(() => validateKsscpMemberRows([duplicate, row()]), /Duplicate KSSCP member pairingId/);
  }
});

test('KSSCP contract: malformed rows fail the entire export', () => {
  for (const invalid of [null, [], 7, 'member']) {
    assert.throws(() => validateKsscpMemberRows([row(), invalid]), /Invalid KSSCP member record/);
  }
});

test('KSSCP contract: strict identifiers reject missing, non-string and overlong values even on inactive rows', () => {
  for (const field of ['institutionId', 'pairingId']) {
    for (const value of [undefined, '', '  ', 42, {}, 'x'.repeat(129)]) {
      assert.throws(() => validateKsscpMemberRows([row({ status: 'REVOKED', [field]: value })]),
        new RegExp('KSSCP member ' + field));
    }
  }
});

test('KSSCP contract: unknown status and missing names fail closed', () => {
  for (const status of [undefined, 'UNKNOWN', 'active', 1]) {
    assert.throws(() => validateKsscpMemberRows([row({ status })]), /Invalid KSSCP member status/);
  }
  for (const name of [undefined, '', '  ', 42]) {
    assert.throws(() => validateKsscpMemberRows([row({ status: 'PENDING', name })]), /KSSCP member name required/);
  }
});

test('KSSCP gateway integration: configured duplicate export never returns a registry snapshot', t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ksscp-contract-test-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const exportPath = path.join(dir, 'members.json');
  const pairingDir = path.join(dir, 'pairings');
  fs.mkdirSync(pairingDir);
  const now = Date.now();
  fs.writeFileSync(exportPath, JSON.stringify({
    schemaVersion: '1.0.0',
    source: 'KSSCP_TRUST_REGISTRY_EXPORT',
    issuedAt: new Date(now - 60_000).toISOString(),
    expiresAt: new Date(now + 60_000).toISOString(),
    members: [row(), row({ status: 'REVOKED' })],
  }));
  const script = `
    const assert = require('node:assert/strict');
    const { loadUsettlRegistry } = require(${JSON.stringify(path.resolve(__dirname, '../dist/index.js'))});
    assert.throws(() => loadUsettlRegistry(), /Duplicate KSSCP member pairingId/);
  `;
  const result = spawnSync(process.execPath, ['-e', script], {
    encoding: 'utf8',
    env: {
      ...process.env,
      NODE_DESK_USETTL_DIR: dir,
      NODE_DESK_REGISTRY_DIR: pairingDir,
      NODE_DESK_USETTL_MEMBER_REGISTRY_PATH: exportPath,
    },
  });
  assert.equal(result.status, 0, result.stderr);
});
