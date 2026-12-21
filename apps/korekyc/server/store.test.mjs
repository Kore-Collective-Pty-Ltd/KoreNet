import test from 'node:test';
import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Store } from './store.mjs';
import { DatabaseSync } from 'node:sqlite';
import { createCase } from './domain.mjs';

const actor = { tenantId: 'test-tenant', subject: 'test-owner', roles: ['Kyc.Applicant'] };
const make = () => createCase(actor, { fullName: 'FICTIONAL-ENCRYPTION-TEST', idNumber: '9001015678088' }, 'test-v1');

test('case and evidence survive reopening without plaintext at rest', () => {
  const folder = mkdtempSync(join(tmpdir(), 'korekyc-test-'));
  const key = randomBytes(32);
  const path = join(folder, 'test.db');
  let store = new Store(path, key, 30);
  try {
    const record = make();
    store.transaction(() => {
      store.save(record, 'kyc.created', actor, 'test-correlation');
      store.putEvidence(record.id, 'evidence-test', Buffer.from('FICTIONAL-IMAGE-BYTES'));
    });
    store.close();
    assert.equal(readFileSync(path).includes(Buffer.from('FICTIONAL-ENCRYPTION-TEST')), false);
    assert.equal(readFileSync(path).includes(Buffer.from('FICTIONAL-IMAGE-BYTES')), false);
    store = new Store(path, key, 30);
    assert.equal(store.get(record.id).profile.fullName, 'FICTIONAL-ENCRYPTION-TEST');
    assert.equal(store.getEvidence(record.id, 'evidence-test').toString(), 'FICTIONAL-IMAGE-BYTES');
    assert.equal(store.pending().length, 1);
    assert.equal(store.list({ ...actor, tenantId: 'other' }).length, 0);
  } finally { store.close(); rmSync(folder, { recursive: true }); }
});

test('authenticated encryption rejects ciphertext changes and context swaps', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    const encrypted = store.seal(Buffer.from('test'), 'case-a');
    assert.throws(() => store.open(encrypted, 'case-b'));
    encrypted[30] ^= 1;
    assert.throws(() => store.open(encrypted, 'case-a'));
  } finally { store.close(); }
});

test('idempotency is atomic, payload-bound, and revision updates reject stale writes', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    const action = () => store.save(make(), 'kyc.created', actor, 'test-correlation');
    const first = store.idempotent(actor, 'key', 'create', 'hash', action);
    assert.deepEqual(store.idempotent(actor, 'key', 'create', 'hash', action), first);
    assert.equal(store.list(actor).length, 1);
    assert.throws(() => store.idempotent(actor, 'key', 'create', 'different', action), { status: 409 });
    assert.throws(() => store.transaction(() => store.save(first, 'update', actor, 'test', 0)), { status: 409 });
    assert.equal(store.get(first.id).revision, 1);
    assert.equal(store.pending().length, 1);
  } finally { store.close(); }
});

test('retention removes evidence and profiles while preserving non-PII audit', () => {
  const store = new Store(':memory:', randomBytes(32), 1);
  try {
    const record = store.transaction(() => store.save(make(), 'kyc.created', actor, 'test'));
    store.putEvidence(record.id, 'image', Buffer.from('test'));
    assert.equal(store.purgeExpired(new Date(Date.now() + 2 * 86400000).toISOString()), 1);
    assert.throws(() => store.get(record.id), { status: 404 });
    assert.throws(() => store.getEvidence(record.id, 'image'), { status: 404 });
    assert.equal(store.history(record.id).at(-1).eventType, 'kyc.retention.expired');
  } finally { store.close(); }
});

test('replay cannot return old profiles, expired cases, or an expired request', () => {
  const store = new Store(':memory:', randomBytes(32), 1);
  try {
    const action = () => store.save(make(), 'kyc.created', actor, 'test');
    const first = store.idempotent(actor, 'key', 'create', 'hash', action);
    store.transaction(() => store.save({ ...first, profile: { fullName: 'Changed' } }, 'update', actor, 'test', first.revision));
    assert.throws(() => store.idempotent(actor, 'key', 'create', 'hash', action), { code: 'idempotency_stale' });
    store.db.prepare('UPDATE cases SET expires = ? WHERE id = ?').run('2000-01-01T00:00:00.000Z', first.id);
    assert.throws(() => store.idempotent(actor, 'key', 'create', 'hash', action), { status: 404 });
    store.db.prepare('UPDATE requests SET expires = ?').run('2000-01-01T00:00:00.000Z');
    assert.throws(() => store.idempotent(actor, 'key', 'create', 'hash', action), { code: 'idempotency_expired' });
  } finally { store.close(); }
});

test('save is atomic without an outer transaction and protects immutable metadata', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    const first = store.save(make(), 'created', actor, 'test');
    for (const changed of [{ ownerId: 'other' }, { tenantId: 'other' }, { createdAt: 'changed' }, { legalHold: { active: true } }]) {
      assert.throws(() => store.save({ ...first, ...changed }, 'update', actor, 'test', 1), { code: 'immutable_case_fields' });
    }
    const audit = store.audit;
    store.audit = () => { throw new Error('audit unavailable'); };
    assert.throws(() => store.save({ ...first, status: 'submitted' }, 'submit', actor, 'test', 1), /audit unavailable/);
    assert.equal(store.get(first.id).revision, 1);
    assert.equal(store.get(first.id).status, 'draft');
    store.audit = audit;
    store.transaction(() => {
      store.putEvidence(first.id, 'original', Buffer.from('original'));
      assert.throws(() => store.transaction(() => {
        store.removeEvidence(first.id, 'original');
        store.putEvidence(first.id, 'replacement', Buffer.from('replacement'));
        store.save(first, 'update', actor, 'test', 0);
      }), { code: 'revision_conflict' });
      assert.equal(store.getEvidence(first.id, 'original').toString(), 'original');
      assert.throws(() => store.getEvidence(first.id, 'replacement'), { status: 404 });
    });
    assert.equal(store.history(first.id).length, 1);
  } finally { store.close(); }
});

test('case pages use indexed status filters and decrypt only the requested page', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    const expected = [];
    for (let index = 0; index < 12; index++) {
      const record = store.save({ ...make(), status: index % 2 ? 'draft' : 'submitted' }, 'created', actor, 'test');
      if (record.status === 'submitted') expected.unshift(record.id);
    }
    const open = store.open.bind(store);
    let decryptedCases = 0;
    store.open = (payload, context) => {
      if (!context.startsWith('case-page:')) decryptedCases++;
      return open(payload, context);
    };
    const page = store.listPage(actor, { status: 'submitted', limit: 2 });
    assert.equal(decryptedCases, 2);
    assert.deepEqual(page.items.map(record => record.id), expected.slice(0, 2));
    assert.ok(page.nextCursor);
    const second = store.listPage(actor, { status: 'submitted', limit: 4, cursor: page.nextCursor });
    assert.deepEqual(second.items.map(record => record.id), expected.slice(2));
    assert.equal(second.nextCursor, null);
    const plan = store.db.prepare('EXPLAIN QUERY PLAN SELECT id, sequence FROM cases WHERE tenant = ? AND owner = ? AND status = ? AND expires > ? AND sequence <= ? AND sequence < ? ORDER BY sequence DESC LIMIT ?')
      .all(store.hash(actor.tenantId), store.hash(actor.subject), store.hash('submitted'), '', 100, 100, 3);
    assert.ok(plan.some(row => row.detail.includes('case_page_owner_status')));
    assert.equal(store.listPage({ ...actor, subject: 'other' }).items.length, 0);
    assert.equal(store.listPage({ ...actor, tenantId: 'other', roles: ['Kyc.Reviewer'] }, { review: true }).items.length, 0);
    assert.throws(() => store.listPage(actor, { review: true }), { status: 403 });
  } finally { store.close(); }
});

test('opaque cursors reject tampering, invalid shape, expiry, and changed access scopes', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    store.save(make(), 'created', actor, 'test');
    store.save(make(), 'created', actor, 'test');
    const cursor = store.listPage(actor, { limit: 1 }).nextCursor;
    assert.throws(() => store.listPage(actor, { cursor: `${cursor}=` }), { code: 'invalid_cursor' });
    assert.throws(() => store.listPage(actor, { cursor: `A${cursor.slice(1)}` === cursor ? `B${cursor.slice(1)}` : `A${cursor.slice(1)}` }), { code: 'invalid_cursor' });
    for (const changed of [{ subject: 'other' }, { tenantId: 'other' }]) {
      assert.throws(() => store.listPage({ ...actor, ...changed }, { cursor }), { code: 'invalid_cursor' });
    }
    assert.throws(() => store.listPage(actor, { cursor, status: 'draft' }), { code: 'invalid_cursor' });
    assert.throws(() => store.listPage({ ...actor, roles: ['Kyc.Reviewer'] }, { cursor, review: true }), { code: 'invalid_cursor' });
    const context = `case-page:${store.hash(JSON.stringify([actor.tenantId, actor.subject, false, null]))}`;
    for (const body of [{ version: 1, high: 2, before: 1, expires: 0 }, { version: 1, high: 2, before: 3, expires: Date.now() + 10000 }]) {
      const invalid = store.seal(Buffer.from(JSON.stringify(body)), context).toString('base64url');
      assert.throws(() => store.listPage(actor, { cursor: invalid }), { code: 'invalid_cursor' });
    }
    for (const limit of [0, 101, 1.5, NaN]) assert.throws(() => store.listPage(actor, { limit }), { status: 422 });
  } finally { store.close(); }
});

test('page watermark excludes new inserts and deletion does not recycle ordering keys', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    const oldest = store.save(make(), 'created', actor, 'test');
    const middle = store.save(make(), 'created', actor, 'test');
    const newest = store.save(make(), 'created', actor, 'test');
    const first = store.listPage(actor, { limit: 1 });
    assert.equal(first.items[0].id, newest.id);
    store.deleteCase(newest.id, actor, 'test', 1);
    store.deleteCase(middle.id, actor, 'test', 1);
    const inserted = store.save(make(), 'created', actor, 'test');
    const second = store.listPage(actor, { cursor: first.nextCursor, limit: 1 });
    assert.deepEqual(second.items.map(record => record.id), [oldest.id]);
    assert.equal(second.nextCursor, null);
    assert.equal(store.listPage(actor).items[0].id, inserted.id);
  } finally { store.close(); }
});

test('held expired data is retained but unreadable and released data is purged', () => {
  const store = new Store(':memory:', randomBytes(32), 1);
  const reviewer = { ...actor, subject: 'reviewer', roles: ['Kyc.Reviewer'] };
  try {
    const record = store.save(make(), 'created', actor, 'test');
    store.putEvidence(record.id, 'image', Buffer.from('private image'));
    store.setLegalHold(record.id, reviewer, true, 'Retention for documented review', 'test', 1);
    assert.throws(() => store.deleteCase(record.id, actor, 'test', 2), { code: 'case_on_hold' });
    store.db.prepare('UPDATE cases SET expires = ? WHERE id = ?').run('2000-01-01T00:00:00.000Z', record.id);
    assert.equal(store.purgeExpired(), 0);
    assert.equal(store.db.prepare('SELECT COUNT(*) AS count FROM evidence WHERE case_id = ?').get(record.id).count, 1);
    assert.throws(() => store.get(record.id), { status: 404 });
    assert.throws(() => store.getEvidence(record.id, 'image'), { status: 404 });
    assert.equal(store.listPage(reviewer, { review: true }).items.length, 0);
    assert.throws(() => store.setLegalHold(record.id, actor, false, 'Retention requirement ended', 'test', 2), { status: 403 });
    assert.throws(() => store.setLegalHold(record.id, reviewer, false, 'Retention requirement ended', 'test', 1), { code: 'revision_conflict' });
    assert.equal(store.holdTarget(record.id).profile, undefined);
    store.setLegalHold(record.id, reviewer, false, 'Retention requirement ended', 'test', 2);
    assert.equal(store.purgeExpired(), 1);
    assert.equal(store.history(record.id).at(-1).eventType, 'kyc.retention.expired');
  } finally { store.close(); }
});

test('deletion replays only a receipt, and old create requests cannot restore deleted data', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    const create = () => store.save(make(), 'created', actor, 'test');
    const record = store.idempotent(actor, 'create', 'create', 'input', create);
    store.putEvidence(record.id, 'image', Buffer.from('private'));
    const remove = () => store.deleteCase(record.id, actor, 'test', 1);
    const receipt = store.idempotent(actor, 'delete', `delete:${record.id}`, 'input', remove);
    assert.deepEqual(store.idempotent(actor, 'delete', `delete:${record.id}`, 'input', remove), receipt);
    assert.throws(() => store.idempotent(actor, 'create', 'create', 'input', create), { status: 404 });
    assert.equal(store.db.prepare('SELECT COUNT(*) AS count FROM evidence').get().count, 0);
    for (const row of store.db.prepare('SELECT id, payload FROM requests').all()) {
      const cached = JSON.parse(store.open(row.payload, row.id).toString());
      assert.equal(cached.profile, undefined);
      assert.equal(cached.evidence, undefined);
    }
    assert.equal(store.history(record.id).at(-1).eventType, 'kyc.case.deleted');
  } finally { store.close(); }
});

test('legacy database migration indexes encrypted cases and strips cached PII', () => {
  const folder = mkdtempSync(join(tmpdir(), 'korekyc-migration-'));
  const key = randomBytes(32);
  const path = join(folder, 'legacy.db');
  const codec = new Store(':memory:', key, 30);
  const record = { ...make(), expiresAt: new Date(Date.now() + 86400000).toISOString() };
  const legacy = new DatabaseSync(path);
  let store;
  try {
    legacy.exec(`CREATE TABLE cases(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, owner TEXT NOT NULL,
      revision INTEGER NOT NULL, expires TEXT NOT NULL, payload BLOB NOT NULL);
      CREATE TABLE requests(id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, expires TEXT NOT NULL, payload BLOB NOT NULL);`);
    legacy.prepare('INSERT INTO cases VALUES(?, ?, ?, ?, ?, ?)').run(record.id, codec.hash(actor.tenantId), codec.hash(actor.subject), 1,
      record.expiresAt, codec.seal(Buffer.from(JSON.stringify(record)), record.id));
    const requestId = codec.hash(`${actor.tenantId}:${actor.subject}:create:key`);
    legacy.prepare('INSERT INTO requests VALUES(?, ?, ?, ?)').run(requestId, 'input', record.expiresAt,
      codec.seal(Buffer.from(JSON.stringify(record)), requestId));
    legacy.close();
    store = new Store(path, key, 30);
    assert.equal(store.listPage(actor, { status: 'draft' }).items[0].id, record.id);
    assert.equal(store.idempotent(actor, 'key', 'create', 'input', () => { throw new Error('must not rerun'); }).id, record.id);
    const cache = store.db.prepare('SELECT payload FROM requests WHERE id = ?').get(requestId);
    assert.deepEqual(JSON.parse(store.open(cache.payload, requestId).toString()), { id: record.id, revision: 1 });
  } finally { store?.close(); codec.close(); if (legacy.isOpen) legacy.close(); rmSync(folder, { recursive: true }); }
});
test('idNumber migration pushes pre-field cases back to draft and audits it', () => {
  const folder = mkdtempSync(join(tmpdir(), 'korekyc-idnumber-'));
  const key = randomBytes(32);
  const path = join(folder, 'idnumber.db');
  const legacy = { ...make(), status: 'submitted',
    profile: { fullName: 'FICTIONAL-LEGACY-TEST' },
    expiresAt: new Date(Date.now() + 86400000).toISOString() };
  const current = { ...make(), status: 'submitted',
    expiresAt: new Date(Date.now() + 86400000).toISOString() };
  let store;
  try {
    const first = new Store(path, key, 30);
    first.save(legacy, 'kyc.case.submitted', actor, 'test');
    first.save(current, 'kyc.case.submitted', actor, 'test');
    first.close();
    store = new Store(path, key, 30);
    assert.equal(store.get(legacy.id).status, 'draft');
    assert.equal(store.get(legacy.id).revision, 2);
    assert.equal(store.history(legacy.id).at(-1).eventType, 'kyc.migration.field_required');
    assert.equal(store.get(current.id).status, 'submitted');
    assert.equal(store.get(current.id).revision, 1);
    assert.equal(store.history(current.id).at(-1).eventType, 'kyc.case.submitted');
  } finally { store?.close(); rmSync(folder, { recursive: true }); }
});
