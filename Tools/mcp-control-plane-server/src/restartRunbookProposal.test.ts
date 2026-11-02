import {
  BITCOIN_HEALTH_RESTART_SERVICE_ID,
  SVC_ROLLOUT_RESTART_RUNBOOK_ID,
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

  it.each(['fabric-data', 'mcp-fabric-proxy', 'koreid', 'hummingbird'])(
    'proposes the governed service restart runbook for allowlisted %s',
    (serviceId) => {
      const proposal = buildRestartRunbookProposal(
        serviceId,
        'control plane degraded',
        '3d8f1a2e-7b4c-4e5f-9a01-2b3c4d5e6f70'
      );

      expect(proposal.status).toBe('PROPOSED');
      if (proposal.status !== 'PROPOSED') {
        throw new Error(`Unexpected proposal status: ${proposal.status}`);
      }
      expect(proposal.runbookId).toBe(SVC_ROLLOUT_RESTART_RUNBOOK_ID);
      expect(proposal.parameters.serviceId).toBe(serviceId);
      expect(proposal.confirmationPhrase).toBe(
        `CONFIRM RUNBOOK EXECUTION: ${SVC_ROLLOUT_RESTART_RUNBOOK_ID}`
      );
    }
  );

  it('blocks unsupported local mappings without claiming live registry absence', () => {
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
    expect(proposal.note).toBe(
      'No local restart mapping exists for serviceId unknown-service. Live runbook registration has not been checked.'
    );
    expect(proposal).not.toHaveProperty('runbookId');
    expect(proposal).not.toHaveProperty('confirmationPhrase');
  });

  describe.each([BITCOIN_HEALTH_RESTART_SERVICE_ID, 'korepulse', 'unknown-service'])(
    '%s proposal provenance and reason validation',
    (serviceId) => {
      const correlationId = '224e07ee-d004-4bda-a96c-2d08752138c9';

      it('reports local-only provenance without registration, execution or expiry claims', () => {
        const proposal = buildRestartRunbookProposal(serviceId, 'health timeout', correlationId);

        expect(proposal).toMatchObject({
          registered: false,
          executed: false,
          correlationId,
          provenance: {
            source: 'mcp-control-plane-server',
            basis: 'LOCAL_STATIC_MAPPING',
            liveRegistrationChecked: false,
          },
        });
        expect(proposal.provenance.note).toContain('not the live registry');
        expect(proposal.provenance.note).toContain('not verified live registrations');
        expect(proposal).not.toHaveProperty('expiresAt');
      });

      it('trims the reason while preserving its internal content', () => {
        const proposal = buildRestartRunbookProposal(serviceId, ' \t health  timeout\r\n', correlationId);

        expect(proposal.status === 'PROPOSED' ? proposal.parameters.reason : proposal.reason)
          .toBe('health  timeout');
      });

      it.each(['', '   ', '\t\r\n'])('rejects blank reason %j', (reason) => {
        expect(() => buildRestartRunbookProposal(serviceId, reason, correlationId))
          .toThrow('Restart proposal reason must not be blank.');
      });
    }
  );
});
