const test = require('node:test');
const assert = require('node:assert/strict');
const { finalityOverview, finalityRequirements } = require('../dist/finalityRead.js');

test('settlement scope and authority are explicit without assessing a transaction', () => {
  const result = finalityRequirements();
  assert.equal(result.decision, 'NOT_ASSESSED');
  assert.equal(result.settlementEvidence.operationalAuthority, 'EVIDENCE_AND_VISIBILITY_ONLY');
  assert.deepEqual(result.settlementEvidence.candidateFeed.scope, ['tenantId', 'reportingBankBic']);
  assert.equal(result.settlementEvidence.candidateFeed.recordAccess, 'INSTITUTIONAL_BACKEND_ONLY');
  assert.match(result.settlementEvidence.authority['UV/OmniView'], /Read-only/);
});

test('unavailable sources stay unavailable in the operational view', async () => {
  const result = await finalityOverview('request-id', async (name) => {
    if (name === 'sentinel.health') throw new Error('unavailable');
    return { reachable: true };
  });
  assert.deepEqual(result.sections.find(({ name }) => name === 'sentinel.health'),
    { name: 'sentinel.health', status: 'UNAVAILABLE' });
  assert.equal(result.transactionFinality, 'NOT_ASSESSED');
});
