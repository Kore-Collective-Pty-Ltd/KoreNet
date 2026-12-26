import {
  executeVectorZuluProposalRunbook,
  VECTOR_ZULU_PROPOSAL_RUNBOOK_ID,
} from './vectorZuluProposalRunbook';

const parameters = {
  transferId: 'VZ-PROP-a77a1edcbe7d435eb1907aa0',
  uetr: 'd13a4cb3-518d-4eeb-84d6-b117c198159d',
  amount: '1.00',
  currency: 'USD',
  expectedStatus: 'PENDING_APPROVAL',
  expectedMovementStatus: 'PENDING_APPROVAL',
  beneficiaryInstruction: {
    accountReference: 'beneficiary-ref-redacted',
    bankIdentifier: 'BANKZAJJ',
  },
  railInstruction: {
    rail: 'SWIFT',
    messageType: 'pacs.008.001.08',
    adapterRunbookId: 'RB-RAIL-SPECIFIC-REVIEW-001',
  },
  executionIntentObject: {
    runbookId: VECTOR_ZULU_PROPOSAL_RUNBOOK_ID,
    transferId: 'VZ-PROP-a77a1edcbe7d435eb1907aa0',
    requestedAction: 'VERIFY_PROPOSAL_AND_INSTRUCTIONS',
    verificationOnly: true,
  },
};

describe('executeVectorZuluProposalRunbook', () => {
  it('verifies the durable proposal without moving value', async () => {
    const fetchImpl = jest.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        transferId: parameters.transferId,
        uetr: parameters.uetr,
        status: 'PENDING_APPROVAL',
        movementStatus: 'PENDING_APPROVAL',
        proposalOnly: true,
        executionEnabled: false,
        approvalProcess: {
          mode: 'PROGRAMMATIC_AUTH_THEN_RUNBOOK',
          runbookRegistered: true,
          directExecutionSupported: false,
        },
      }),
    });

    const result = await executeVectorZuluProposalRunbook({
      parameters,
      correlationId: 'f2b5656e-aa10-4cd5-9f62-d33fcc2c611b',
      apiBase: 'https://vector-api.example',
      fetchImpl,
    });

    expect(result.runbookId).toBe(VECTOR_ZULU_PROPOSAL_RUNBOOK_ID);
    expect(result.status).toBe('COMPLETED');
    expect(result.executionStatus).toBe('VERIFIED_PENDING_RAIL_ADAPTER');
    expect(result.verificationOnly).toBe(true);
    expect(result.movementExecuted).toBe(false);
    expect(result.proposal.status).toBe('PENDING_APPROVAL');
    expect(result.instructionSummary.beneficiaryReferenceSha256).toMatch(/^[a-f0-9]{64}$/);
    expect(JSON.stringify(result)).not.toContain('beneficiary-ref-redacted');
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it('fails closed when complete beneficiary and rail instructions are absent', async () => {
    await expect(executeVectorZuluProposalRunbook({
      parameters: {
        transferId: parameters.transferId,
        uetr: parameters.uetr,
        amount: parameters.amount,
        currency: parameters.currency,
        expectedStatus: 'PENDING_APPROVAL',
        expectedMovementStatus: 'PENDING_APPROVAL',
      },
      correlationId: 'c3b5656e-aa10-4cd5-9f62-d33fcc2c611b',
      fetchImpl: jest.fn(),
    })).rejects.toThrow('Missing required parameter object: beneficiaryInstruction');
  });

  it('fails closed when durable movement state is no longer pending', async () => {
    const fetchImpl = jest.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        transferId: parameters.transferId,
        uetr: parameters.uetr,
        status: 'PENDING_APPROVAL',
        movementStatus: 'SETTLED',
        proposalOnly: true,
        executionEnabled: false,
        approvalProcess: {
          mode: 'PROGRAMMATIC_AUTH_THEN_RUNBOOK',
          runbookRegistered: true,
          directExecutionSupported: false,
        },
      }),
    });

    await expect(executeVectorZuluProposalRunbook({
      parameters,
      correlationId: 'd4b5656e-aa10-4cd5-9f62-d33fcc2c611b',
      fetchImpl,
    })).rejects.toThrow('movementStatus is not PENDING_APPROVAL');
  });

  it('fails closed when the intent requests anything other than verification', async () => {
    await expect(executeVectorZuluProposalRunbook({
      parameters: {
        ...parameters,
        executionIntentObject: {
          ...parameters.executionIntentObject,
          verificationOnly: false,
        },
      },
      correlationId: 'e5b5656e-aa10-4cd5-9f62-d33fcc2c611b',
      fetchImpl: jest.fn(),
    })).rejects.toThrow('executionIntentObject.verificationOnly must be true');
  });
});
