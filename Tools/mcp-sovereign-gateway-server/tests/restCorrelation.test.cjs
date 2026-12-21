const { test } = require('node:test');
const assert = require('node:assert/strict');

const { requestCorrelationId } = require('../dist/index.js');

function reqWithCorrelation(value) {
  return { header: name => (name.toLowerCase() === 'x-korenet-correlationid' ? value : undefined) };
}

test('REST tool calls preserve bounded caller correlation IDs and fall back safely', () => {
  assert.equal(requestCorrelationId(reqWithCorrelation('corr-capitec-001:audit')), 'corr-capitec-001:audit');
  assert.equal(requestCorrelationId(reqWithCorrelation(' corr-capitec-001:audit ')), 'corr-capitec-001:audit');
  assert.equal(requestCorrelationId({ header: () => undefined, body: { correlationId: 'corr-body-001' } }), 'corr-body-001');
  assert.match(requestCorrelationId(reqWithCorrelation('not safe\r\nvalue')), /^[0-9a-f-]{36}$/i);
  assert.match(requestCorrelationId(reqWithCorrelation(`x${'a'.repeat(200)}`)), /^[0-9a-f-]{36}$/i);
  assert.match(requestCorrelationId(reqWithCorrelation(undefined)), /^[0-9a-f-]{36}$/i);
});
