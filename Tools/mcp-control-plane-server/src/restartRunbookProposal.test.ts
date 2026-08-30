import {
  BITCOIN_HEALTH_RESTART_SERVICE_ID,
  buildRestartRunbookProposal,
} from './restartRunbookProposal';

describe('restart runbook proposal routing', () => {
  it('proposes the Bitcoin restart only for its exact fixed service', () => {
    const proposal = buildRestartRunbookProposal(
      BITCOIN_HEALTH_RESTART_SERVICE_ID,
      'stale ordinal',
      '25e69fea-a8bf-4946-9f5a-44fb72442b73'
    );

    expect(proposal.status).toBe('PROPOSED');
    expect('runbookId' in proposal && proposal.runbookId).toBe('RB-HEALTH-RESTART-001');
  });

  it('routes KorePulse to its deterministic build and rollout runbooks', () => {
    const proposal = buildRestartRunbookProposal(
      'korepulse',
      'health timeout',
      'fda3d95d-2d68-4e39-896c-5aa1becde3ae'
    );

    expect(proposal.status).toBe('BLOCKED_SERVICE_REQUIRES_DETERMINISTIC_ROLLOUT');
    if (proposal.status !== 'BLOCKED_SERVICE_REQUIRES_DETERMINISTIC_ROLLOUT') {
      throw new Error(`Unexpected proposal status: ${proposal.status}`);
    }
    expect('requiredRunbooks' in proposal && proposal.requiredRunbooks).toEqual([
      {
        runbookId: 'RB-KOREPULSE-IMAGE-BUILD-001',
        confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-IMAGE-BUILD-001',
      },
      {
        runbookId: 'RB-KOREPULSE-ROLLOUT-001',
        confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-ROLLOUT-001',
      },
    ]);
    expect(proposal.stateChanged).toBe(false);
  });

  it('fails closed for services without a reviewed restart contract', () => {
    const proposal = buildRestartRunbookProposal(
      'unknown-service',
      'restart requested',
      '224e07ee-d004-4bda-a96c-2d08752138c9'
    );

    expect(proposal.status).toBe('BLOCKED_UNSUPPORTED_SERVICE');
    if (proposal.status !== 'BLOCKED_UNSUPPORTED_SERVICE') {
      throw new Error(`Unexpected proposal status: ${proposal.status}`);
    }
    expect(proposal.stateChanged).toBe(false);
  });
});
