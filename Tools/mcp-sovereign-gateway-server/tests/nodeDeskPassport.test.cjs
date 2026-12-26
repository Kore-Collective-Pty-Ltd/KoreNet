const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { deskFixture } = require('./deskPassportFixture.cjs');
const { callerContext, requireDeskPassport, passportStatus } = require(
  process.env.TEST_NATIVE_TYPESCRIPT ? '../src/nodeDeskPassport.ts' : '../dist/nodeDeskPassport.js'
);
const { nativeCrossingArgs } = require(
  process.env.TEST_NATIVE_TYPESCRIPT ? '../src/nativePolicy.ts' : '../dist/nativePolicy.js'
);
process.env.KORENET_NATIVE_POLICY = fs.readFileSync(path.resolve(__dirname, '../../../config/native-settlement/native-routing.json'), 'utf8');
const selected = nativeCrossingArgs({});
const subject = {
  fromBank: 'a', toBank: 'a', financial: true, reference: 'case-1', currency: 'ZAR', minorUnits: '100',
  legs: [{ bankNodeId: 'a', accountId: 'one', type: 'DEBIT', currency: 'ZAR' },
    { bankNodeId: 'a', accountId: 'two', type: 'CREDIT', currency: 'ZAR' }],
};
function fixture(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'desk-grant-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return deskFixture(dir, subject.reference, subject.legs, 'a');
}
function run(caller, action = 'crossing_create', item = subject) {
  return callerContext.run(caller, () => requireDeskPassport(action, selected, item));
}
test('only the identity bound to the mandate may act', t => {
  const { caller } = fixture(t);
  const result = run(caller);
  assert.equal(result.operation, 'nodedesk.crossing_create');
  assert.match(result.mandateDigest, /^[a-f0-9]{64}$/);
  assert.equal(JSON.stringify(result).includes('fixture'), false);
  assert.throws(() => run({ ...caller, authenticationMethod: 'shared-bearer' }), /DELEGATED_WRITE_REQUIRED/);
  for (const override of [{ oid: 'other' }, { tid: 'other' }, { azp: 'other' }, { scp: 'KoreNet.Read' }, { exp: 1 }]) {
    assert.throws(() => run({ ...caller, verifiedClaims: { ...caller.verifiedClaims, ...override } }), /PASSPORT/);
  }
});
test('signed scope is exact across the entire workflow', t => {
  const { caller, claims, write } = fixture(t);
  for (const action of ['crossing_create', 'reservation_create', 'crossing_match', 'crossing_settle', 'settlement_register']) {
    assert.doesNotThrow(() => run(caller, action));
  }
  for (const action of ['ledger_post', 'usettl_admit']) assert.throws(() => run(caller, action), /MANDATE/);
  for (const override of [{ minorUnits: '777777778' }, { reference: 'other' }, { currency: 'USD' },
    { legs: [...subject.legs].reverse() }, { legs: [{ ...subject.legs[0], bankNodeId: 'other' }] }]) {
    assert.throws(() => run(caller, 'crossing_create', { ...subject, ...override }), /PASSPORT/);
  }
  for (const override of [{ engine: '*' }, { pipeline: 'other' }, { network: 'other' }, { mode: 'slt' }, { fromBank: '*' }]) {
    write({ grants: [{ ...claims.grants[0], ...override }] });
    assert.throws(() => run(caller), /MANDATE/);
  }
});
test('reject wrong issuer, audience, signature, token type, lifetime, state or revision', t => {
  const { caller, now, write } = fixture(t);
  for (const change of [{ iss: 'other' }, { aud: 'other' }, { exp: now }, { exp: now + 600 },
    { nbf: now + 120 }, { allowedRails: ['internal'] }, { status: 'SUSPENDED' }, { policyRevision: 'old' }]) {
    write(change);
    assert.throws(() => run(caller), /MANDATE/);
  }
  write({}, {}, { typ: 'JWT' });
  assert.throws(() => run(caller), /MANDATE/);
  const token = write();
  write({}, { passports: [token.replace(/\.[^.]+$/, '.AA')] });
  assert.throws(() => run(caller), /MANDATE/);
  write({}, { passports: [token, token] });
  assert.throws(() => run(caller), /MANDATE/);
});
test('revocation, expiry of the snapshot or missing mount stops the next step', t => {
  const { caller, claims, now, write } = fixture(t);
  run(caller);
  for (const id of [claims.passportId, claims.jti]) {
    write({}, { revoked: [id] });
    assert.throws(() => run(caller, 'crossing_settle'), /MANDATE/);
  }
  write({}, { asOf: now - 121 });
  assert.throws(() => run(caller), /UNAVAILABLE/);
  fs.unlinkSync(process.env.NODEDESK_PASSPORT_STATE);
  assert.equal(passportStatus().authorization, 'BLOCKED');
  assert.throws(() => run(caller), /UNAVAILABLE/);
});

test('SLT requires its own reference-bound grant at every stage', t => {
  const { caller, claims, write } = fixture(t);
  const item = { ...subject, reference: 'STL-case-1' };
  const slt = nativeCrossingArgs({ settlementMode: 'slt' });
  const check = op => callerContext.run(caller, () => requireDeskPassport(op, slt, item));
  write({ grants: claims.grants.map(g => ({ ...g, reference: item.reference })) });
  assert.throws(() => check('crossing_create'), /MANDATE/);
  write({ grants: claims.grants.map(g => ({ ...g, mode: 'slt', reference: item.reference })) });
  for (const op of ['crossing_create', 'reservation_create', 'crossing_match', 'crossing_settle', 'settlement_register']) {
    assert.doesNotThrow(() => check(op));
  }
  assert.throws(() => run(caller, 'crossing_create', item), /MANDATE/);
  item.reference = 'STL-other';
  assert.throws(() => check('crossing_create'), /MANDATE/);
});
