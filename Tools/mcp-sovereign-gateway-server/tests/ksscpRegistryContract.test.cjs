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

test('KSSCP rejects non-string identifiers before BIC or node matching', () => {
  for (const key of ['bic', 'candidateBic', 'bankNodeId']) {
    assert.throws(() => validateKsscpMemberRows([row({ [key]: ['fixture'] })]), /identity field/);
  }
});

test('KSSCP reload handles rotation, revocation, ambiguity and untrusted root metadata', t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ksscp-rotation-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const exportPath = path.join(dir, 'members.json');
  const roots = ['first', 'second'].map(bankNodeId => ({
    bankNodeId, bic: 'TSTBZAJJ', ksscpStatus: 'ACTIVE', ksscpPairingId: 'stale', ksscpMemberRegistry: true,
  }));
  fs.writeFileSync(path.join(dir, 'member-bank-roots.json'), JSON.stringify({ members: roots }));
  const script = `
    const assert = require('node:assert/strict');
    const fs = require('node:fs');
    const { loadUsettlRegistry } = require(${JSON.stringify(path.resolve(__dirname, '../dist/index.js'))});
    const file = process.env.NODE_DESK_USETTL_MEMBER_REGISTRY_PATH;
    const entry = ${JSON.stringify(row({ bankNodeId: 'first', bic: 'TSTBZAJJ' }))};
    const rotate = (members, changes = {}) => {
      fs.writeFileSync(file + '.new', JSON.stringify({
        schemaVersion: '1.0.0', source: 'KSSCP_TRUST_REGISTRY_EXPORT', members,
        issuedAt: new Date(Date.now() - 60000).toISOString(),
        expiresAt: new Date(Date.now() + 60000).toISOString(), ...changes,
      }));
      fs.renameSync(file + '.new', file);
      return loadUsettlRegistry().members;
    };
    const initial = rotate([entry]);
    assert.equal(initial.get('first').ksscpPairingId, entry.pairingId);
    assert.equal(initial.get('second').ksscpMemberRegistry, undefined);
    const revoked = rotate([{ ...entry, status: 'REVOKED' }]).get('first');
    assert.equal(revoked.ksscpMemberRegistry, undefined);
    assert.equal(revoked.ksscpPairingId, undefined);
    assert.equal(revoked.ksscpStatus, undefined);
    assert.throws(() => rotate([{ ...entry, bankNodeId: undefined }]), /Ambiguous KSSCP BIC/);
    assert.throws(() => rotate([{ ...entry, bic: 'OTHRZAJJ' }]), /Conflicting KSSCP node BIC/);
    const other = { ...entry, bankNodeId: ' FIRST ', pairingId: 'second-pairing' };
    for (const rows of [[other, entry], [entry, other]]) {
      assert.throws(() => rotate(rows), /Ambiguous KSSCP node pairing/);
    }
    assert.throws(() => rotate([entry], { issuedAt: new Date(Date.now()-60000).toISOString().slice(0,-1) }), /malformed/);
    fs.unlinkSync(file);
    assert.throws(() => loadUsettlRegistry(), /unavailable/);
  `;
  const result = spawnSync(process.execPath, ['-e', script], {
    encoding: 'utf8', env: { ...process.env, NODE_DESK_USETTL_DIR: dir,
      NODE_DESK_REGISTRY_DIR: path.join(dir, 'pairings'), NODE_DESK_USETTL_MEMBER_REGISTRY_PATH: exportPath },
  });
  assert.equal(result.status, 0, result.stderr);
});

test('KSSCP active export collisions require explicit node IDs; manifest fallback must be unique', t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ksscp-bic-collision-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const exportPath = path.join(dir, 'members.json');
  const pairingDir = path.join(dir, 'pairings');
  fs.mkdirSync(pairingDir);
  const script = `
    const assert = require('node:assert/strict');
    const fs = require('node:fs');
    const path = require('node:path');
    const { loadUsettlRegistry } = require(${JSON.stringify(path.resolve(__dirname, '../dist/index.js'))});
    const row = ${JSON.stringify(row({ bic: 'TSTBZAJJ' }))};
    const other = { ...row, institutionId: 'other-fixture', pairingId: 'other-pairing' };
    const write = (members) => fs.writeFileSync(process.env.NODE_DESK_USETTL_MEMBER_REGISTRY_PATH,
      JSON.stringify({ schemaVersion: '1.0.0', source: 'KSSCP_TRUST_REGISTRY_EXPORT', members,
        issuedAt: new Date(Date.now()-60000).toISOString(), expiresAt: new Date(Date.now()+60000).toISOString() }));
    const manifest = (bankNodeId, pairingId) => ({ bankNodeId, pairingId, bankTenantId: 'TSTBZAJJ-TENANT',
      revocationState: 'active', expiresAt: new Date(Date.now()+60000).toISOString() });
    const saveManifest = (name, data) => fs.writeFileSync(path.join(process.env.NODE_DESK_REGISTRY_DIR, name), JSON.stringify(data));
    saveManifest('fallback.json', manifest('unknown-node', 'fallback-pairing'));
    for (const rows of [[row, other], [other, row], [{...row, bankNodeId: 'first'}, other],
      [other, {...row, bankNodeId: 'first'}]]) {
      write(rows);
      assert.throws(() => loadUsettlRegistry(), /Ambiguous KSSCP BIC/);
    }
    write([row]);
    assert.equal(loadUsettlRegistry().members.get('fixture-bank').pairingManifestPresent, true);
    const explicit = [{...row, bankNodeId: 'first'}, {...other, bankNodeId: 'second'}];
    for (const rows of [explicit, [...explicit].reverse()]) {
      write(rows);
      const snapshot = loadUsettlRegistry();
      assert.equal(snapshot.pairingManifests.matchedManifests, 0);
      assert.deepEqual(snapshot.pairingManifests.invalid, [{file: 'fallback.json', reason: 'ambiguous-bic-match'}]);
      assert.equal(snapshot.members.get('first').pairingManifestPresent, false);
      assert.equal(snapshot.members.get('second').pairingManifestPresent, false);
    }
    saveManifest('explicit.json', manifest('second', 'explicit-pairing'));
    const result = loadUsettlRegistry();
    assert.equal(result.members.get('second').pairingManifestPairingId, 'explicit-pairing');
    assert.equal(result.members.get('first').pairingManifestPresent, false);
  `;
  const result = spawnSync(process.execPath, ['-e', script], {
    encoding: 'utf8', env: { ...process.env, NODE_DESK_USETTL_DIR: dir,
      NODE_DESK_REGISTRY_DIR: pairingDir, NODE_DESK_USETTL_MEMBER_REGISTRY_PATH: exportPath },
  });
  assert.equal(result.status, 0, result.stderr);
});
