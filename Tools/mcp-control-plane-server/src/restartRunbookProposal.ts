export const BITCOIN_HEALTH_RESTART_RUNBOOK_ID = 'RB-HEALTH-RESTART-001';
export const BITCOIN_HEALTH_RESTART_SERVICE_ID = 'korenet-akskoreneet-bitcoin-node';

export type RestartRunbookProposal =
  | {
      status: 'PROPOSED';
      runbookId: typeof BITCOIN_HEALTH_RESTART_RUNBOOK_ID;
      parameters: { serviceId: string; reason: string };
      expectedOutcome: string;
      confirmationPhrase: string;
      executionTool: 'runbooks_execute';
      note: string;
      correlationId: string;
    }
  | {
      status: 'BLOCKED_SERVICE_REQUIRES_DETERMINISTIC_ROLLOUT';
      serviceId: string;
      reason: string;
      requiredRunbooks: Array<{
        runbookId: string;
        confirmationPhrase: string;
      }>;
      stateChanged: false;
      note: string;
      correlationId: string;
    }
  | {
      status: 'BLOCKED_UNSUPPORTED_SERVICE';
      serviceId: string;
      reason: string;
      stateChanged: false;
      note: string;
      correlationId: string;
    };

export function buildRestartRunbookProposal(
  serviceId: string,
  reason: string,
  correlationId: string
): RestartRunbookProposal {
  if (serviceId === BITCOIN_HEALTH_RESTART_SERVICE_ID) {
    return {
      status: 'PROPOSED',
      runbookId: BITCOIN_HEALTH_RESTART_RUNBOOK_ID,
      parameters: { serviceId, reason },
      expectedOutcome: 'Replace only the stale Bitcoin StatefulSet ordinal after its fixed preconditions pass',
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${BITCOIN_HEALTH_RESTART_RUNBOOK_ID}`,
      executionTool: 'runbooks_execute',
      note: 'Fixed-scope Bitcoin recovery. This control-plane MCP server never restarts workloads directly.',
      correlationId,
    };
  }

  if (serviceId === 'korepulse') {
    return {
      status: 'BLOCKED_SERVICE_REQUIRES_DETERMINISTIC_ROLLOUT',
      serviceId,
      reason,
      requiredRunbooks: [
        {
          runbookId: 'RB-KOREPULSE-IMAGE-BUILD-001',
          confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-IMAGE-BUILD-001',
        },
        {
          runbookId: 'RB-KOREPULSE-ROLLOUT-001',
          confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-ROLLOUT-001',
        },
      ],
      stateChanged: false,
      note: 'KorePulse is not eligible for the Bitcoin restart runbook. Build and roll out an immutable KorePulse image through its dedicated governed runbooks.',
      correlationId,
    };
  }

  return {
    status: 'BLOCKED_UNSUPPORTED_SERVICE',
    serviceId,
    reason,
    stateChanged: false,
    note: `No reviewed restart runbook is registered for serviceId ${serviceId}.`,
    correlationId,
  };
}
