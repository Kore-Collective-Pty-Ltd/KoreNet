import test from 'node:test';
import assert from 'node:assert/strict';
import { randomBytes, randomUUID } from 'node:crypto';
import { Store } from './store.mjs';
import { Operations, eventMessages, fanOutTopics, integrationContract } from './operations.mjs';
import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import { readFileSync } from 'node:fs';

test('canonical fan-out excludes arbitrary data and preserves tenant/correlation routing', () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    const event = store.audit('kyc.legal_hold.applied', { subject: 'test-user', tenantId: 'test-tenant' }, randomUUID(), 'test-case');
    const messages = eventMessages({ ...event, rawPhoto: 'forbidden', profile: 'forbidden' }, ['control-plane-events'], value => store.hash(value));
    assert.deepEqual(messages.map(value => value.topic), ['operations-events', 'control-plane-events']);
    assert.equal(messages[0].body.eventType, 'kyc.legal-hold.applied');
    assert.equal(messages[0].body.tenantId, 'test-tenant');
    assert.equal(messages[0].body.correlationId, event.correlationId);
    assert.equal(messages[0].body.data.mode, 'OMEGA_FULL');
    assert.ok(!JSON.stringify(messages).includes('forbidden'));
    assert.ok(!JSON.stringify(messages).includes('test-case'));
    assert.throws(() => fanOutTopics('korenet-payment-errors'));
    const snapshot = JSON.parse(readFileSync(new URL('../config/shared-contracts.json', import.meta.url), 'utf8'));
    const validator = new Ajv2020({ strict: false });
    addFormats(validator);
    const validate = validator.compile(snapshot.eventEnvelope);
    for (const message of messages) assert.equal(validate(message.body), true, JSON.stringify(validate.errors));
    assert.equal(snapshot.productFabric.executionMode, 'human-rbac-and-bpm');
    assert.ok(snapshot.productFabric.transportTrunks.includes('servicebus'));
  } finally { store.close(); }
});

test('partial fan-out retries stable messages and only acknowledges full delivery', async () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  const first = store.audit('kyc.case.created', null, randomUUID());
  const sent = [];
  let fail = true;
  let now = Date.now();
  const operations = new Operations({ store, topics: ['control-plane-events'], now: () => now,
    publish: async message => { sent.push(message); if (fail && message.topic === 'control-plane-events') throw new Error('test outage'); } });
  try {
    assert.equal(operations.status().delivery, 'UNKNOWN');
    await operations.runOnce();
    assert.equal(operations.status().delivery, 'FAIL');
    assert.ok(store.pending().some(event => event.id === first.id));
    fail = false;
    await operations.runOnce();
    assert.equal(operations.status().delivery, 'PASS');
    assert.equal(store.pending().length, 0);
    assert.equal(sent[0].messageId, sent[2].messageId);
    assert.ok(operations.status().downstreamConsumers.every(item => item.state === 'UNKNOWN'));
    now += 120001;
    assert.equal(operations.status().delivery, 'UNKNOWN');
  } finally { store.close(); }
});

test('missing dependencies never report ready and repeated failures do not flood the outbox', async () => {
  assert.equal(new Operations({}).status().database, 'MISSING');
  const store = new Store(':memory:', randomBytes(32), 30);
  try {
    store.audit('kyc.case.created', null, randomUUID());
    const operations = new Operations({ store, publish: async () => { throw new Error('test outage'); } });
    await operations.runOnce();
    const count = store.outboxStatus().pending;
    await operations.runOnce();
    assert.equal(store.outboxStatus().pending, count);
    assert.equal(new Operations({ store }).status().delivery, 'MISSING');
  } finally { store.close(); }
});

test('KoreVaults is the upgrade base without implying shared financial storage or deployed access', () => {
  assert.equal(integrationContract.basePlatform.name, 'KoreVaults');
  assert.equal(integrationContract.basePlatform.entrypoint, '/kyc');
  assert.equal(integrationContract.basePlatform.evidenceStorage, 'korekyc-encrypted-store');
  assert.equal(integrationContract.basePlatform.financialVaultMutation, false);
  assert.equal(integrationContract.basePlatform.integrationState, 'SOURCE_IMPLEMENTED_DEPLOYMENT_UNVERIFIED');
  assert.ok(Object.isFrozen(integrationContract.basePlatform));
});