const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { readApiBearer, apiDenial } = require('../dist/apiAuth.js');
const origin = 'https://api.korenet.cloud';

test('reads rotation from disk and fails closed on removal or malformed material', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ull-read-'));
  const file = path.join(dir, 'token');
  try {
    assert.throws(() => readApiBearer(origin, file), /unavailable/);
    for (const input of ['', 'bad', 'a.b.c\r\ninvalid']) {
      fs.writeFileSync(file, input);
      assert.throws(() => readApiBearer(origin, file), /projection invalid/);
    }
    // Parser inputs only. No HTTP request or simulated API success.
    for (const input of ['a.b.c', 'd.e.f']) {
      fs.writeFileSync(file, input + '\n');
      assert.equal(readApiBearer(origin, file), input);
    }
    fs.unlinkSync(file);
    assert.throws(() => readApiBearer(origin, file), /unavailable/);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('rejects credentials for alternate origins before reading files', () => {
  for (const url of ['http://api.korenet.cloud', origin + '.invalid', origin + '@example.org']) {
    assert.throws(() => readApiBearer(url, ''), /origin/);
  }
});

test('API denial retains status without exposing query details', () => {
  for (const status of [401, 403]) {
    const err = apiDenial(status, '/status?details=private');
    assert.equal(err.statusCode, status);
    assert.equal(err.message.includes('private'), false);
  }
});
