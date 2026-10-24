export const BITCOIN_HEALTH_RESTART_RUNBOOK_ID = 'RB-HEALTH-RESTART-001';
export const BITCOIN_HEALTH_RESTART_SERVICE_ID = 'korenet-akskoreneet-bitcoin-node';
export const SVC_ROLLOUT_RESTART_RUNBOOK_ID = 'RB-SVC-ROLLOUT-RESTART-001';

// Services with a registered governed restart path via RB-SVC-ROLLOUT-RESTART-001.
// Allowlist lives in config/runbooks/RB-SVC-ROLLOUT-RESTART-001.yaml; this map
// only decides which serviceIds may produce a proposal.
export const SVC_RESTART_ALLOWED_SERVICE_IDS: ReadonlySet<string> = new Set([
  'fabric-data',
  'mcp-fabric-proxy',
  'koreid',
  'hummingbird',
]);

type ProposalProvenance = {
  registered: false;
  executed: false;
  provenance: {
    source: 'mcp-control-plane-server';
    basis: 'LOCAL_STATIC_MAPPING';
    liveRegistrationChecked: false;
    note: string;
  };
};

export type RestartRunbookProposal = ProposalProvenance & (
  | {
      status: 'PROPOSED';
      runbookId:
        | typeof BITCOIN_HEALTH_RESTART_RUNBOOK_ID
        | typeof SVC_ROLLOUT_RESTART_RUNBOOK_ID;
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
    });

export function buildRestartRunbookProposal(
  serviceId: string,
  reason: string,
  correlationId: string
): RestartRunbookProposal {
  const normalizedReason = reason.trim();
  if (!normalizedReason) {
    throw new Error('Restart proposal reason must not be blank.');
  }

  const metadata: ProposalProvenance = {
    registered: false,
    executed: false,
    provenance: {
      source: 'mcp-control-plane-server',
      basis: 'LOCAL_STATIC_MAPPING',
      liveRegistrationChecked: false,
      note: 'This builder neither registers nor executes runbooks. Registration flags describe this proposal only, not the live registry. Listed runbook IDs are local mappings, not verified live registrations.',
    },
  };

  if (serviceId === BITCOIN_HEALTH_RESTART_SERVICE_ID) {
    return {
      ...metadata,
      status: 'PROPOSED',
      runbookId: BITCOIN_HEALTH_RESTART_RUNBOOK_ID,
      parameters: { serviceId, reason: normalizedReason },
      expectedOutcome: 'Replace only the stale Bitcoin StatefulSet ordinal after its fixed preconditions pass',
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${BITCOIN_HEALTH_RESTART_RUNBOOK_ID}`,
      executionTool: 'runbooks_execute',
      note: 'Fixed-scope Bitcoin recovery. This control-plane MCP server never restarts workloads directly.',
      correlationId,
    };
  }

  if (serviceId === 'korepulse') {
    return {
      ...metadata,
      status: 'BLOCKED_SERVICE_REQUIRES_DETERMINISTIC_ROLLOUT',
      serviceId,
      reason: normalizedReason,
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

  if (SVC_RESTART_ALLOWED_SERVICE_IDS.has(serviceId)) {
    return {
      ...metadata,
      status: 'PROPOSED',
      runbookId: SVC_ROLLOUT_RESTART_RUNBOOK_ID,
      parameters: { serviceId, reason: normalizedReason },
      expectedOutcome: `Governed rollout-restart of the allowlisted deployments backing ${serviceId}; readiness verified via kubectl rollout status`,
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${SVC_ROLLOUT_RESTART_RUNBOOK_ID}`,
      executionTool: 'runbooks_execute',
      note: 'Allowlisted governed restart (RB-SVC-ROLLOUT-RESTART-001). This control-plane MCP server never restarts workloads directly.',
      correlationId,
    };
  }

  return {
    ...metadata,
    status: 'BLOCKED_UNSUPPORTED_SERVICE',
    serviceId,
    reason: normalizedReason,
    stateChanged: false,
    note: `No local restart mapping exists for serviceId ${serviceId}. Live runbook registration has not been checked.`,
    correlationId,
  };
}
