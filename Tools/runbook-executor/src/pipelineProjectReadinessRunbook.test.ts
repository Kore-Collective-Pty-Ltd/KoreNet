import { join } from 'node:path';
import {
  executePipelineProjectReadiness,
  PIPELINE_PROJECT_READINESS_ACTION,
} from './pipelineProjectReadinessRunbook';

const manifestPath = join(
  __dirname,
  '..',
  '..',
  '..',
  'config',
  'pipeline-project-one-install.json'
);

function parameters(runbookId: string): Record<string, unknown> {
  return {
    executionIntentObject: {
      runbookId,
      requestedAction: PIPELINE_PROJECT_READINESS_ACTION,
      verificationOnly: true,
    },
  };
}

describe('Pipeline Project readiness binding', () => {
  it('binds every canonical ID to deterministic verification-only readiness', () => {
    const ids = [
      'RB-PIPELINE-MASTER-001',
      'RB-REGISTRATION-VERSION-001',
      'RB-STATUS-PRECEDENCE-001',
      'RB-ORCHESTRATOR-BINDINGS-001',
      'RB-FLEET-DELEGATION-001',
      'RB-FABRIC-WRITE-001',
      'RB-TEAMS-GRAPH-001',
      'RB-EVENT-ROUTING-001',
      'RB-MONITORING-HEALTH-001',
      'RB-INCIDENT-RECOVERY-001',
      'RB-CONTINUITY-DR-001',
      'RB-KOREBANK-INTEGRATION-001',
      'RB-TENANT-PROVENANCE-001',
      'RB-VECTOR-ZULU-H2H-EXECUTE-V1',
      'RB-OPEN-ITEMS-001',
      'RB-ACCEPTANCE-CERTIFICATION-001',
      'RB-AI-SUPPORT-BOUNDARY-001',
      'RB-FLEET-MCP-GOVERNANCE-001',
      'RB-OPERATIONAL-DEPLOYMENT-001',
      'RB-ONE-INSTALL-MANIFEST-001',
    ];

    for (const runbookId of ids) {
      const result = executePipelineProjectReadiness({
        runbookId,
        parameters: parameters(runbookId),
        correlationId: '63df0d4f-8b61-4fbd-98fb-af96e1ac9764',
        manifestPath,
      });

      expect(result.status).toBe('COMPLETED');
      expect(result.verificationOnly).toBe(true);
      expect(result.stateChanged).toBe(false);
      expect(result.moneyMoved).toBe(false);
      expect(result.transmissionPerformed).toBe(false);
      expect(result.executionStatus).toBe('BLOCKED_MISSING_EVIDENCE');
      expect(result.blockers.length).toBeGreaterThan(0);
    }
  });

  it('rejects nested mutation and transmission flags', () => {
    expect(() =>
      executePipelineProjectReadiness({
        runbookId: 'RB-FABRIC-WRITE-001',
        parameters: {
          ...parameters('RB-FABRIC-WRITE-001'),
          request: { write: true },
        },
        correlationId: '9f22db2c-c67d-45c8-ad45-c411f6addcab',
        manifestPath,
      })
    ).toThrow('parameters.request.write=true is not permitted');
  });

  it('keeps Vector Zulu H2H blocked on concrete bank contracts', () => {
    const result = executePipelineProjectReadiness({
      runbookId: 'RB-VECTOR-ZULU-H2H-EXECUTE-V1',
      parameters: parameters('RB-VECTOR-ZULU-H2H-EXECUTE-V1'),
      correlationId: 'a88ea954-a926-4d06-8d7d-7eb4cf560254',
      manifestPath,
    });

    expect(result.blockers).toEqual(
      expect.arrayContaining([
        'authorized rail adapter',
        'bank submission endpoint and authentication contract',
        'idempotency and duplicate-submission contract',
        'bank ACK/NACK response schema',
        'settlement evidence contract',
        'reversal and recovery contract',
      ])
    );
    expect(result.moneyMoved).toBe(false);
    expect(result.transmissionPerformed).toBe(false);
  });

  it('requires an exact verification-only intent', () => {
    expect(() =>
      executePipelineProjectReadiness({
        runbookId: 'RB-PIPELINE-MASTER-001',
        parameters: {
          executionIntentObject: {
            runbookId: 'RB-PIPELINE-MASTER-001',
            requestedAction: 'EXECUTE_PIPELINE_PROJECT',
            verificationOnly: false,
          },
        },
        correlationId: '29a91110-55c4-4389-8db8-cc901eb3fe8c',
        manifestPath,
      })
    ).toThrow('executionIntentObject.verificationOnly must be true');
  });
});
