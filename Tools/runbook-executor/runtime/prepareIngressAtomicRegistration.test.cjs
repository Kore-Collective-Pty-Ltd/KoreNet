const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const { prepare } = require('./prepareIngressAtomicRegistration.cjs');

test('unknown controller cannot be patched', () => {
  assert.throws(() => prepare(Buffer.from('unreviewed'), ''), /Unreviewed live controller/);
});

const baseline = process.env.INGRESS_REGISTRATION_TEST_BASELINE;
const compiled = process.env.INGRESS_REGISTRATION_TEST_COMPILED;
const profile = process.env.INGRESS_REGISTRATION_TEST_PROFILE || 'Ingress';
test('reviewed real baseline is additive and unknown compiled dispatch is rejected', {
  skip: !baseline || !compiled ? 'Explicit frozen baseline and reviewed compiled-source inputs required' : false,
}, () => {
  const before = fs.readFileSync(baseline);
  const source = fs.readFileSync(compiled, 'utf8');
  const result = prepare(before, source, profile);
  assert.equal(result.provenance.originalControllerRecoverableByteForByte, true);
  assert.equal(result.provenance.liveEnablement, false);
  assert.equal(result.provenance.addedRegistrySurfaces, 2);
  assert.equal(result.provenance.addedAsynchronousDispatchers, 1);
  assert.equal(result.provenance.sharedGateLogicModified, false);
  assert.throws(() => prepare(before, '', profile), /shape differs/);
  assert.throws(() => prepare(result.output, source, profile), /Unreviewed live controller/);
});
