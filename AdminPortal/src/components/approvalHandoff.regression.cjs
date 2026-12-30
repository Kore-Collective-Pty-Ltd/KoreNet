const { test } = require('node:test');
const assert = require('node:assert/strict');
const { parseApprovalHandoff, approvalQueuePath, isExactQueueResponse, matchesHandoff } = require('./approvalHandoff.ts');

test('exact ID stays encoded and the request cannot fall into the general queue', () => {
  const handoff = parseApprovalHandoff('?requestId=fixture%26x%3Dy');
  assert.deepEqual(handoff, { kind: 'exact', requestId: 'fixture&x=y' });
  assert.equal(approvalQueuePath(handoff), '/api/v1/approvals/assigned?requestId=fixture%26x%3Dy');
  assert.equal(matchesHandoff('other', handoff), false);
  assert.equal(matchesHandoff('fixture&x=y', handoff), true);
});
test('malformed or ambiguous handoff never loads a generic queue or allows decisions', () => {
  for (const query of ['?requestId=', '?requestId=a&requestId=b', '?requestId=%20a', '?requestId=%00', '?requestId=' + 'a'.repeat(201)]) {
    const handoff = parseApprovalHandoff(query);
    assert.equal(handoff.kind, 'invalid');
    assert.throws(() => approvalQueuePath(handoff));
    assert.equal(matchesHandoff('any', handoff), false);
    assert.equal(isExactQueueResponse([], handoff), false);
  }
});
test('owner response must contain exactly the same requested id and never substitute a different record', () => {
  const handoff = parseApprovalHandoff('?requestId=fixture');
  const matching = { id: 'fixture', requestId: 'fixture' };
  assert.equal(isExactQueueResponse([matching], handoff), true);
  for (const items of [[], [null], [matching, matching], [{id:'fixture',requestId:'other'}], [{id:'other',requestId:'fixture'}], {}]) {
    assert.equal(isExactQueueResponse(items, handoff), false);
  }
});
test('unscoped console remains available only without a handoff parameter', () => {
  const handoff = parseApprovalHandoff('');
  assert.equal(approvalQueuePath(handoff), '/api/v1/approvals/queue?limit=100');
  assert.equal(matchesHandoff('fixture', handoff), true);
});
