const { test } = require('node:test');
const assert = require('node:assert/strict');
const { canonicalHash, prepareArgoChange } = require('../dist/argoOperations');
const correlationId = '23841fca-d342-43d6-ad64-efbc0816bfce';

test('suspension prepares an exact gated handoff, never executes', () => {
  const proposal = prepareArgoChange({ action: 'SUSPEND', expectedSnapshotSha256: 'a'.repeat(64) }, correlationId);
  assert.equal(proposal.executed, false);
  assert.equal(proposal.parameters.execute, true);
  assert.equal(proposal.pnrPreflightRequired, true);
  assert.equal(proposal.approvalEnvelopeRequired, true);
  assert.equal(proposal.scope.controllers.length, 2);
  assert.equal(proposal.parameters.executionIntentObject.movesMoney, false);
});

test('restoration binds the original suspension rather than caller-selected replicas', () => {
  const proposal = prepareArgoChange({ action: 'RESTORE', suspensionId: correlationId, expectedSnapshotSha256: 'b'.repeat(64) }, correlationId);
  assert.equal(proposal.parameters.suspensionId, correlationId);
  assert.throws(() => prepareArgoChange({ action: 'RESTORE', suspensionId: correlationId, replicas: 9 }, correlationId));
});

test('rejects arbitrary targets and incomplete or invalid inputs', () => {
  assert.throws(() => prepareArgoChange({ action: 'SUSPEND', expectedSnapshotSha256: 'a'.repeat(64), namespace: 'default' }, correlationId));
  assert.throws(() => prepareArgoChange({ action: 'SUSPEND' }, correlationId));
  assert.throws(() => prepareArgoChange({ action: 'RESTORE', suspensionId: '../../escape' }, correlationId));
  assert.throws(() => prepareArgoChange({ action: 'SUSPEND', expectedSnapshotSha256: 'a'.repeat(64) }, 'invalid'));
});

test('snapshot hashing is independent of object property ordering', () => {
  assert.equal(canonicalHash({ name: 'argo', spec: { replicas: 1, enabled: true } }), canonicalHash({ spec: { enabled: true, replicas: 1 }, name: 'argo' }));
  assert.notEqual(canonicalHash({ replicas: 1 }), canonicalHash({ replicas: 0 }));
});