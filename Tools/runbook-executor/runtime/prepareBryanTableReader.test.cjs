const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const { prepare } = require('./prepareBryanTableReader.cjs');
test('refuses unknown controller bytes', () => {
  assert.throws(() => prepare(Buffer.from('unknown'), ''), /Unreviewed live controller/);
});
test('patches the explicit frozen current parent additively, and rejects unknown dispatch shape', {
  skip: !process.env.BRYAN_READER_BASELINE || !process.env.BRYAN_READER_COMPILED,
}, () => {
  const before = fs.readFileSync(process.env.BRYAN_READER_BASELINE);
  const compiled = fs.readFileSync(process.env.BRYAN_READER_COMPILED, 'utf8');
  const result = prepare(before, compiled);
  assert.equal(result.provenance.originalControllerRecoverableByteForByte, true);
  assert.equal(result.provenance.addedRegistrationSurfaces, 2);
  assert.equal(result.provenance.addedAsyncDispatchers, 1);
  assert.equal(result.provenance.gateLogicChanged, false);
  assert.throws(() => prepare(before, ''), /shape differs/);
  assert.throws(() => prepare(result.output, compiled), /Unreviewed live controller/);
});
