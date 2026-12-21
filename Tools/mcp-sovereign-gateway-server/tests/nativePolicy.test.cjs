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
    { settlementMode: 'slt' }, { mode: 'dlt-broadcast' }, { mode: 'slt', settlementMode: 'unified' },
    { policyRevision: 'old' }]) assert.throws(() => nativeCrossingArgs(args));
  reset(doc => { doc.definitions[1].enabled = false; });
  assert.throws(() => nativeCrossingArgs({}), /DISABLED/);
  reset(doc => { doc.allowedCombinations = []; });
  assert.equal(nativePolicyStatus().enabled, false);
  assert.throws(() => nativeCrossingArgs({}), /DENIED/);
});
test('a mode needs its own exact tuple', () => {
  reset(doc => { doc.allowedCombinations[0].mode = 'slt'; });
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
