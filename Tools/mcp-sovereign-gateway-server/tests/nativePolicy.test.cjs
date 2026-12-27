const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.resolve(__dirname, '../../../config/native-settlement/native-routing.json'), 'utf8');
const { nativeCrossingArgs, nativePolicyStatus } = require(
  process.env.TEST_NATIVE_TYPESCRIPT ? '../src/nativePolicy.ts' : '../dist/nativePolicy.js'
);
function reset(mutate = () => {}) {
  const doc = JSON.parse(source);
  mutate(doc);
  process.env.KORENET_NATIVE_POLICY = JSON.stringify(doc);
}

test('resolve canonical names and preserve the existing input', () => {
  reset();
  for (const rail of ['USETTL', 'USettle', 'Universal Settlement', 'unified-settlement', 'UNIFIED']) {
    const input = { rail, amount: '1.23' };
    const result = nativeCrossingArgs(input);
    assert.equal(result.amount, input.amount);
    assert.equal(result.settlementMode, 'unified');
    assert.equal(result.policyRevision, nativePolicyStatus().revision);
    assert.equal(input.settlementMode, undefined);
  }
});
test('reject cross-role, unknown, disabled and stale requests', () => {
  reset();
  for (const args of [{ network: 'unified' }, { rail: 'SWIFT' }, { pipeline: 'USETTL' },
    { settlementMode: 'stl' }, { mode: 'dlt-broadcast' }, { mode: 'slt', settlementMode: 'unified' },
    { policyRevision: 'old' }]) assert.throws(() => nativeCrossingArgs(args));
  reset(doc => { doc.definitions[1].enabled = false; });
  assert.throws(() => nativeCrossingArgs({}), /DISABLED/);
  reset(doc => { doc.allowedCombinations = []; });
  assert.equal(nativePolicyStatus().enabled, false);
  assert.throws(() => nativeCrossingArgs({}), /DENIED/);
});
test('a mode needs its own exact tuple', () => {
  reset(doc => { doc.allowedCombinations = [doc.allowedCombinations[1]]; });
  assert.equal(nativeCrossingArgs({ mode: 'slt' }).settlementMode, 'slt');
  assert.throws(() => nativeCrossingArgs({}), /DENIED/);
});
test('missing, malformed, duplicate or privilege-bearing policy fails closed', () => {
  delete process.env.KORENET_NATIVE_POLICY;
  assert.throws(() => nativeCrossingArgs({}), /INVALID/);
  for (const mutate of [
    d => { d.definitions[0].aliases = ['SWIFT']; }, d => { d.definitions[0].scope = 'BANK'; },
    d => { d.allowedCombinations[0].mode = '*'; }, d => { d.definitions.push(d.definitions[0]); },
    d => { d.allowedCombinations.push(d.allowedCombinations[0]); }, d => { d.autoApprove = true; }
  ]) {
    reset(mutate);
    assert.throws(() => nativeCrossingArgs({}), /INVALID/);
  }
});

test('preserve SLT for reference-only transitions and reject drift', () => {
  const { pinnedTransition, stlTracking } = require(
    process.env.TEST_NATIVE_TYPESCRIPT ? '../src/nativePolicy.ts' : '../dist/nativePolicy.js'
  );
  reset();
  const selected = nativeCrossingArgs({ mode: 'SLT' });
  const saved = { settlementMode: selected.settlementMode, policyRevision: selected.policyRevision };
  assert.equal(pinnedTransition({}, saved).settlementMode, 'slt');
  assert.throws(() => pinnedTransition({ mode: 'unified' }, saved), /MODE_CONFLICT/);
  assert.throws(() => pinnedTransition({ policyRevision: 'stale' }, saved), /REVISION/);
  assert.throws(() => pinnedTransition({}, { ...saved, policyRevision: undefined }), /UNPINNED/);
  assert.deepEqual(stlTracking('NDX-test'), {});
  assert.deepEqual(stlTracking('STL-Test-123'), { settlementReference: 'STL-Test-123' });
  for (const bad of ['STL-', 'STL-../item', 'STL-abc\n', 'stl-1', 'STL-' + '1'.repeat(157)]) {
    assert.throws(() => stlTracking(bad), /INVALID_STL/);
  }
});
