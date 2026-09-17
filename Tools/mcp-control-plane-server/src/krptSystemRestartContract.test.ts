import {
  BITCOIN_HEALTH_RESTART_RUNBOOK_ID,
  BITCOIN_HEALTH_RESTART_SERVICE_ID,
  buildRestartRunbookProposal,
} from './restartRunbookProposal';

describe('KRPT.SYSTEM.RESTART existing restart contract boundary', () => {
  const correlationId = '32913443-f26a-4834-af45-c40b3c553a91';

  it('preserves the exact existing Bitcoin proposal without declaring canonical execution', () => {
    const proposal = buildRestartRunbookProposal(
      BITCOIN_HEALTH_RESTART_SERVICE_ID, 'stale ordinal', correlationId,
    );

    expect(proposal.status).toBe('PROPOSED');
    if (proposal.status !== 'PROPOSED') throw new Error('Expected fixed-scope proposal');
    expect(proposal.runbookId).toBe(BITCOIN_HEALTH_RESTART_RUNBOOK_ID);
    expect(proposal.parameters).toEqual({
      serviceId: BITCOIN_HEALTH_RESTART_SERVICE_ID, reason: 'stale ordinal',
    });
    expect(proposal.confirmationPhrase).toBe('CONFIRM RUNBOOK EXECUTION: RB-HEALTH-RESTART-001');
    expect(proposal.executionTool).toBe('runbooks_execute');
    expect(proposal.registered).toBe(false);
    expect(proposal.executed).toBe(false);
    expect(proposal.provenance.liveRegistrationChecked).toBe(false);
    expect(proposal).not.toHaveProperty('approvalEnvelope');
    expect(proposal).not.toHaveProperty('triggerId');
  });

  it.each([
    'KRPT.SYSTEM.RESTART',
    'bitcoin-node',
    'korenet-akskoreneet-bitcoin-node ',
    'KORENET-AKSKORENEET-BITCOIN-NODE',
    'korenet-akskoreneet-bitcoin-node/../korepulse',
    '*',
  ])('does not broaden the fixed restart scope for %j', (serviceId) => {
    const proposal = buildRestartRunbookProposal(serviceId, 'inspect restart', correlationId);

    expect(proposal.status).toBe('BLOCKED_UNSUPPORTED_SERVICE');
    expect(proposal).toMatchObject({
      serviceId, correlationId, registered: false, executed: false, stateChanged: false,
      provenance: { basis: 'LOCAL_STATIC_MAPPING', liveRegistrationChecked: false },
    });
    expect(proposal).not.toHaveProperty('runbookId');
    expect(proposal).not.toHaveProperty('confirmationPhrase');
    expect(proposal).not.toHaveProperty('executionTool');
  });

  it('never substitutes the Bitcoin restart for the dedicated KorePulse rollout', () => {
    const proposal = buildRestartRunbookProposal('korepulse', 'health timeout', correlationId);

    expect(proposal.status).toBe('BLOCKED_SERVICE_REQUIRES_DETERMINISTIC_ROLLOUT');
    if (proposal.status !== 'BLOCKED_SERVICE_REQUIRES_DETERMINISTIC_ROLLOUT') {
      throw new Error('Expected dedicated rollout requirement');
    }
    expect(proposal.requiredRunbooks.map(runbook => runbook.runbookId)).toEqual([
      'RB-KOREPULSE-IMAGE-BUILD-001', 'RB-KOREPULSE-ROLLOUT-001',
    ]);
    expect(proposal.stateChanged).toBe(false);
    expect(proposal).not.toHaveProperty('executionTool');
  });

  it.each(['', ' ', '\t\r\n'])('requires a nonblank reason before producing a proposal: %j', (reason) => {
    expect(() => buildRestartRunbookProposal(BITCOIN_HEALTH_RESTART_SERVICE_ID, reason, correlationId))
      .toThrow('Restart proposal reason must not be blank.');
  });

  it('is deterministic across repeated calls and does not claim durable acceptance', () => {
    const first = buildRestartRunbookProposal(BITCOIN_HEALTH_RESTART_SERVICE_ID, 'health timeout', correlationId);
    const second = buildRestartRunbookProposal(BITCOIN_HEALTH_RESTART_SERVICE_ID, 'health timeout', correlationId);

    expect(second).toEqual(first);
    expect(second).not.toHaveProperty('receiptId');
    expect(second).not.toHaveProperty('accepted');
    expect(second).not.toHaveProperty('approvalEnvelope');
    expect(second.executed).toBe(false);
  });
});