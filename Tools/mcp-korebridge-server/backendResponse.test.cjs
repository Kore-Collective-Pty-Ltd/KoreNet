const { test } = require('node:test');
const assert = require('node:assert/strict');
require('ts-node').register({ project: `${__dirname}/tsconfig.json`, transpileOnly: true });
const { parseBackendResponse } = require('./src/backendResponse.ts');

for (const body of ['', '   ', '{', '<html>OK</html>', 'null', 'true', '200', '"Healthy"', '{}']) {
  test(`rejects invalid backend body ${JSON.stringify(body)}`, () => {
    assert.throws(() => parseBackendResponse(body, 'application/json'), /Backend response/);
  });
}

for (const contentType of [null, '', 'text/html', 'text/plain']) {
  test(`rejects non-JSON content type ${contentType}`, () => {
    assert.throws(() => parseBackendResponse('{}', contentType), /JSON content type/);
  });
}

test('preserves JSON objects, arrays and explicit unhealthy evidence', () => {
  for (const body of [{ status: 'Unavailable' }, [], [{ id: 'transfer-1' }]]) {
    assert.deepEqual(parseBackendResponse(JSON.stringify(body), 'application/json; charset=utf-8'), body);
  }
  assert.deepEqual(parseBackendResponse('{"status":"Unavailable"}', 'application/vnd.korenet+json'), { status: 'Unavailable' });
});