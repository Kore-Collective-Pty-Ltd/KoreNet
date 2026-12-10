import {
  handleMercantileSbsaRequest,
  MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
} from './mercantileSbsaBwMaidenZar45000Handler';

const request = {
  amount: '45000.00',
  currency: 'ZAR',
  sourceBic: 'LISAZAJJ',
  sourceAccountRef: '77777777',
  destinationBic: 'SBZAZAJJ',
  destinationAccountRef: '10277185279',
  beneficiaryId: 'BEN-SBZA-10277185279',
  reference: 'MEP45000-20261202-001',
  correlationId: 'a15e605a-5d0f-4974-b6a2-7f5bb45a84df',
  causationId: 'b15e605a-5d0f-4974-b6a2-7f5bb45a84df',
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
  execute: false,
};

test('defaults to validated without submission or settlement', () => {
  expect(handleMercantileSbsaRequest(request)).toMatchObject({
    runbookId: MERCANTILE_SBSA_BW_MAIDEN_ZAR45000_RUNBOOK_ID,
    status: 'VALIDATED_NOT_SUBMITTED',
    submissionAttempted: false,
    movementExecuted: false,
    nodeCrossingCreated: false,
    nodeCrossingSettled: false,
    internrailsPosted: false,
  });
});

test('execute is fail-closed until the live node-crossing adapter is verified', () => {
  expect(handleMercantileSbsaRequest({ ...request, execute: true })).toMatchObject({
    status: 'BLOCKED',
    reason: 'LIVE_NODE_CROSSING_ADAPTER_NOT_VERIFIED',
    submissionAttempted: false,
    movementExecuted: false,
  });
});

test.each([
  { amount: '45000.01' },
  { currency: 'USD' },
  { sourceAccountRef: '77777776' },
  { destinationAccountRef: '10277185270' },
  { execute: 'true' },
])('rejects request drift %j', change => {
  expect(() => handleMercantileSbsaRequest({ ...request, ...change })).toThrow();
});
