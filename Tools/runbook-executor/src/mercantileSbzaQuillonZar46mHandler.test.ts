import {
  handleMercantileSbzaQuillonRequest,
  MERCANTILE_SBZA_QUILLON_STAGES,
  MERCANTILE_SBZA_QUILLON_ZAR46M_RUNBOOK_ID,
} from './mercantileSbzaQuillonZar46mHandler';

const request = {
  amount: '46000000.00',
  currency: 'ZAR',
  sourceBic: 'LISAZAJJ',
  sourceAccountRef: '77777777',
  destinationBic: 'SBZAZAJJ',
  destinationBranchCode: '010945',
  destinationAccountRef: '011730927',
  beneficiaryId: 'BEN-SBZAZAJJ-011730927',
  reference: 'MQF46M-20261223-001',
  uetr: '3f1c2b7e-9a4d-4c1e-8b2f-6d5e4a3b2c1d',
  correlationId: 'd25e605a-5d0f-4974-b6a2-7f5bb45a84df',
  causationId: 'e25e605a-5d0f-4974-b6a2-7f5bb45a84df',
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
  execute: false,
};

test('dry run validates and plans every stage without any state change', () => {
  const result = handleMercantileSbzaQuillonRequest(request);
  expect(result).toMatchObject({
    runbookId: MERCANTILE_SBZA_QUILLON_ZAR46M_RUNBOOK_ID,
    status: 'VALIDATED_NOT_SUBMITTED',
    uetr: request.uetr,
    submissionAttempted: false,
    movementExecuted: false,
    reservationBooked: false,
    pain001Submitted: false,
    cov202Submitted: false,
    nodeCrossingCreated: false,
    ledgerPosted: false,
    bankPosted: false,
  });
  expect(result.stagePlan.map(s => s.stage)).toEqual([...MERCANTILE_SBZA_QUILLON_STAGES]);
  expect(result.stagePlan.every(s => s.status === 'NOT_STARTED')).toBe(true);
});

test('execute is fail-closed with every outstanding blocker', () => {
  expect(handleMercantileSbzaQuillonRequest({ ...request, execute: true })).toMatchObject({
    status: 'BLOCKED',
    blockedReasons: [
      'MERCANTILE_MEMBER_NODE_BLOCKED',
      'BENEFICIARY_NOT_BANK_CONFIRMED',
      'LIVE_NODE_CROSSING_ADAPTER_NOT_VERIFIED',
    ],
    submissionAttempted: false,
    movementExecuted: false,
  });
});

test.each([
  { amount: '46000000.01' },
  { amount: '46000000' },
  { currency: 'USD' },
  { sourceAccountRef: '77777776' },
  { destinationAccountRef: '11730927' },
  { destinationBranchCode: '051001' },
  { reference: 'MEP45000-20261223-001' },
  { uetr: 'not-a-uetr' },
  { uetr: '3f1c2b7e-9a4d-1c1e-8b2f-6d5e4a3b2c1d' },
  { execute: 'true' },
])('rejects request drift %j', change => {
  expect(() => handleMercantileSbzaQuillonRequest({ ...request, ...change })).toThrow();
});
