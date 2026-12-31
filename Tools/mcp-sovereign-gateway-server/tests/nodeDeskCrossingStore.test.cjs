const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { NodeDeskCrossingStore } = require('../dist/nodeDeskCrossingStore.js');

function fixture(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'nodedesk-test-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}
const record = (reference) => ({ reference, status: 'OPEN', openedAt: '2026-12-02T00:00:00Z', correlationId: 'diagnostic-only' });

test('history survives re-instantiation and is visible to a second reader', t => {
  const dir = fixture(t);
  new NodeDeskCrossingStore(dir).create('TEST-1', record('TEST-1'));
  const second = new NodeDeskCrossingStore(dir);
  assert.deepEqual(second.get('TEST-1'), record('TEST-1'));
  assert.deepEqual(second.values(), [record('TEST-1')]);
  assert.equal(second.get('unknown'), undefined);
});
test('duplicate reference cannot overwrite the original', t => {
  const store = new NodeDeskCrossingStore(fixture(t));
  store.create('TEST-2', record('TEST-2'));
  assert.throws(() => store.create('TEST-2', {...record('TEST-2'), status:'changed'}));
  assert.equal(store.get('TEST-2').status, 'OPEN');
});
test('unconfigured and missing stores fail closed', t => {
  const dir = fixture(t);
  for (const store of [new NodeDeskCrossingStore(undefined), new NodeDeskCrossingStore(path.join(dir, 'missing'))]) {
    assert.throws(() => store.get('TEST-3'));
    assert.throws(() => store.values());
    assert.throws(() => store.create('TEST-3', record('TEST-3')));
  }
});
test('interrupted publication is not reported as missing or empty', t => {
  const dir = fixture(t);
  const key = crypto.createHash('sha256').update('TEST-4').digest('hex');
  fs.mkdirSync(path.join(dir, key + '.lock'));
  const store = new NodeDeskCrossingStore(dir);
  assert.throws(() => store.get('TEST-4'), /reconciliation required/);
  assert.throws(() => store.values(), /reconciliation required/);
  assert.throws(() => store.create('TEST-4', record('TEST-4')));
});
test('update persists an atomic state transition for a second reader', t => {
  const dir = fixture(t);
  const store = new NodeDeskCrossingStore(dir);
  store.create('TEST-UPDATE-1', record('TEST-UPDATE-1'));
  const updated = store.update('TEST-UPDATE-1', current => ({ ...current, status: 'MATCHED', matchHash: 'abc123' }));
  assert.equal(updated.status, 'MATCHED');
  assert.equal(new NodeDeskCrossingStore(dir).get('TEST-UPDATE-1').status, 'MATCHED');
  assert.equal(new NodeDeskCrossingStore(dir).get('TEST-UPDATE-1').matchHash, 'abc123');
});
test('update fails closed for missing records and reference mutation', t => {
  const store = new NodeDeskCrossingStore(fixture(t));
  assert.throws(() => store.update('TEST-MISSING', current => current), /does not exist/);
  store.create('TEST-UPDATE-2', record('TEST-UPDATE-2'));
  assert.throws(() => store.update('TEST-UPDATE-2', current => ({ ...current, reference: 'DIFFERENT' })), /reference mismatch/);
  assert.equal(store.get('TEST-UPDATE-2').status, 'OPEN');
});
test('malformed evidence is not reported as absent', t => {
  const dir = fixture(t);
  const key = crypto.createHash('sha256').update('TEST-5').digest('hex');
  fs.writeFileSync(path.join(dir, key + '.json'), '{invalid');
  const store = new NodeDeskCrossingStore(dir);
  assert.throws(() => store.get('TEST-5'));
  assert.throws(() => store.values());
});
test('Node Desk MCP wrappers use a single generated correlation ID', () => {
  const source = fs.readFileSync(path.join(__dirname, '../src/index.ts'), 'utf8');
  const section = source.slice(source.indexOf("(mcpServer.tool as any)('nodedesk.status'"), source.indexOf('  return mcpServer;'));
  const handlers = section.split("(mcpServer.tool as any)('nodedesk.").slice(1);
  assert.equal(handlers.length, 18);
  for (const handler of handlers) {
    assert.equal((handler.match(/uuidv4\(\)/g) || []).length, 1);
    assert.match(handler, /return tool\('nodedesk\.[^']+', corrId, async \(\) => nodeDesk\w+\(corrId/);
  }
});

test('retain SLT mode and STL reference on a durable update', t => {
  const dir = fixture(t);
  const store = new NodeDeskCrossingStore(dir);
  const reference = 'STL-local-1';
  store.create(reference, { ...record(reference), settlementMode: 'slt', settlementReference: reference });
  store.update(reference, current => ({ ...current, status: 'MATCHED' }));
  const saved = new NodeDeskCrossingStore(dir).get(reference);
  assert.equal(saved.settlementMode, 'slt');
  assert.equal(saved.settlementReference, reference);
});
