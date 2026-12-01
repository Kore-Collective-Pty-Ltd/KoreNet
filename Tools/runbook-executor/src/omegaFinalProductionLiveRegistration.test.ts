import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createHash } from 'node:crypto';
import {
  OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
  OMEGAFINAL_PHASES,
  OMEGAFINAL_SOURCE_DOCUMENT,
  OMEGAFINAL_TERMINAL_FLAGS,
  verifyOmegaFinalProductionLiveDocument,
} from './omegaFinalProductionLiveRunbookHandler';
import { dispatchOmegaFinalProductionLiveRunbook } from './omegaFinalProductionLiveRunbookController';
import {
  UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID,
  executeUniversalNodeMeshOmegaFinalRunbook,
} from './universalNodeMeshOmegaFinalRunbook';
import {
  MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID,
  executeMlgIoltaSovereignPayoutRunbook,
} from './mlgIoltaSovereignPayoutRunbook';
import {
  BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID,
  executeBridgeArenaLedgerLiveRunbook,
} from './bridgeArenaLedgerLiveRunbook';

describe('OmegaFinal full production live runbook registration', () => {
  const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

  test('registers the runbook and its committed spec', () => {
    expect(index).toContain('runbookId: OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID');
    expect(index).toContain(
      "specPath: 'config/runbooks/rb-omegafinal-full-production-live-001.yaml'"
    );
    expect(index).toContain("executionPath: 'in-process-complete-runbook-controller'");
    expect(index).toContain("registrationStatus: 'ACTIVE'");
    expect(index).toContain("implementationStatus: 'READY'");
    expect(index).toContain('dispatchOmegaFinalProductionLiveRunbook(');
    expect(
      fs.existsSync(
        path.join(
          __dirname,
          '..',
          '..',
          '..',
          'config',
          'runbooks',
          'rb-omegafinal-full-production-live-001.yaml'
        )
      )
    ).toBe(true);
  });

  test('keeps the runbook behind arming and execution-intent gates', () => {
    const registration = index.slice(
      index.indexOf('runbookId: OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID')
    );
    expect(registration.slice(0, 2_400)).toContain('eligibleOnlyAfterArming: true');
    expect(registration.slice(0, 2_400)).toContain('executionIntentRequired: true');
    expect(registration.slice(0, 2_400)).toContain('movesMoney: false');
    expect(registration.slice(0, 2_400)).toContain('verificationOnly: true');
    expect(registration.slice(0, 2_400)).toContain("risk: 'CRITICAL'");
  });

  test('registered source document digest matches the repository document', () => {
    const docPath = path.join(
      __dirname,
      '..',
      '..',
      '..',
      OMEGAFINAL_SOURCE_DOCUMENT.repositoryPath
    );
    expect(fs.existsSync(docPath)).toBe(true);
    const bytes = fs.readFileSync(docPath);
    const { createHash } = require('node:crypto') as typeof import('node:crypto');
    expect(createHash('sha256').update(bytes).digest('hex')).toBe(
      OMEGAFINAL_SOURCE_DOCUMENT.sha256
    );
    expect(bytes.length).toBe(OMEGAFINAL_SOURCE_DOCUMENT.sizeBytes);
  });

  test('phase register covers 142 phases and 15 terminal flags', () => {
    expect(OMEGAFINAL_PHASES.length).toBe(142);
    expect(OMEGAFINAL_TERMINAL_FLAGS.length).toBe(15);
    expect(OMEGAFINAL_TERMINAL_FLAGS).toContain('OMEGAFINAL_PRODUCTION_VERIFIED');
    expect(OMEGAFINAL_TERMINAL_FLAGS).toContain('ETERNAL_SEAL_VERIFIED');
    expect(OMEGAFINAL_TERMINAL_FLAGS).toContain('PRODUCTION_DATA_AUTHORITY_VERIFIED');
    // amendment A1-A42: data-convergence phases precede Genesis
    const dc = OMEGAFINAL_PHASES.filter(([id]) => id.startsWith('DC'));
    expect(dc.length).toBe(16);
    const genesisIdx = OMEGAFINAL_PHASES.findIndex(([id]) => id === '23');
    const dcIdx = OMEGAFINAL_PHASES.findIndex(([id]) => id === 'DC15');
    expect(dcIdx).toBeGreaterThan(-1);
    expect(dcIdx).toBeLessThan(genesisIdx);
  });

  test('dispatch emits a control-register receipt and claims no terminal state', () => {
    const result = dispatchOmegaFinalProductionLiveRunbook({
      correlationId: '00000000-0000-4000-8000-000000000001',
      parameters: {
        executionIntentObject: {
          runbookId: OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
          requestedAction: 'EXECUTE_OMEGAFINAL_PRODUCTION_CONTROL_REGISTER',
          verificationOnly: true,
        },
        documentEvidence: {
          fileName: OMEGAFINAL_SOURCE_DOCUMENT.fileName,
          sha256: OMEGAFINAL_SOURCE_DOCUMENT.sha256,
          sizeBytes: OMEGAFINAL_SOURCE_DOCUMENT.sizeBytes,
          lastModifiedUtc: OMEGAFINAL_SOURCE_DOCUMENT.lastModifiedUtc,
        },
      },
    });
    expect(result.status).toBe('COMPLETED');
    expect(result.phaseCount).toBe(142);
    expect(result.phases.every((phase) => phase.status === 'CONTROL_REGISTERED')).toBe(true);
    expect(result.terminalState.claimed).toBe(false);
    expect(
      Object.values(result.terminalState.flags).every((flag) => flag === 'NOT_CLAIMED')
    ).toBe(true);
    expect(result.delegatedExecution.movesMoney).toBe(false);
    expect(result.delegatedExecution.executesEternalSeal).toBe(false);
  });

  test('digest mismatch fails closed', () => {
    expect(() =>
      verifyOmegaFinalProductionLiveDocument({
        correlationId: '00000000-0000-4000-8000-000000000002',
        documentEvidence: {
          fileName: OMEGAFINAL_SOURCE_DOCUMENT.fileName,
          sha256: '0'.repeat(64),
          sizeBytes: OMEGAFINAL_SOURCE_DOCUMENT.sizeBytes,
          lastModifiedUtc: OMEGAFINAL_SOURCE_DOCUMENT.lastModifiedUtc,
        },
      })
    ).toThrow(/sha256 does not match/);
  });

  describe('sealed evidence evaluation', () => {
    let evidenceDir: string;
    const writeArtifact = (body: Record<string, unknown>): string => {
      const payload = Buffer.from(JSON.stringify(body), 'utf8');
      const digest = createHash('sha256').update(payload).digest('hex');
      fs.writeFileSync(path.join(evidenceDir, `${digest}.json`), payload);
      return digest;
    };
    const baseParams = () => ({
      executionIntentObject: {
        runbookId: OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
        requestedAction: 'EXECUTE_OMEGAFINAL_PRODUCTION_CONTROL_REGISTER',
        verificationOnly: true,
      },
      documentEvidence: {
        fileName: OMEGAFINAL_SOURCE_DOCUMENT.fileName,
        sha256: OMEGAFINAL_SOURCE_DOCUMENT.sha256,
        sizeBytes: OMEGAFINAL_SOURCE_DOCUMENT.sizeBytes,
        lastModifiedUtc: OMEGAFINAL_SOURCE_DOCUMENT.lastModifiedUtc,
      },
    });

    beforeEach(() => {
      evidenceDir = fs.mkdtempSync(path.join(os.tmpdir(), 'omegafinal-evidence-'));
      process.env['KORENET_EVIDENCE_DIR'] = evidenceDir;
    });
    afterEach(() => {
      delete process.env['KORENET_EVIDENCE_DIR'];
      fs.rmSync(evidenceDir, { recursive: true, force: true });
    });

    test('terminal flag upgrades to VERIFIED only on an attesting sealed artifact', () => {
      const digest = writeArtifact({ terminalFlag: 'GENESIS_SEALED', verdict: 'VERIFIED' });
      const result = dispatchOmegaFinalProductionLiveRunbook({
        correlationId: '00000000-0000-4000-8000-000000000003',
        parameters: { ...baseParams(), terminalEvidence: { GENESIS_SEALED: digest } },
      });
      expect(result.terminalState.flags['GENESIS_SEALED']).toBe('VERIFIED');
      expect(result.terminalState.verifiedFlagCount).toBe(1);
      expect(result.terminalState.claimed).toBe(false);
      const flag = result.terminalState.flagEvidence.find((f) => f.flag === 'GENESIS_SEALED');
      expect(flag?.evidenceStatus).toBe('VERIFIED');
      expect(flag?.evidenceDigest).toBe(digest);
    });

    test('non-attesting artifact leaves the flag NOT_CLAIMED', () => {
      const digest = writeArtifact({ someOtherField: 'unrelated', verdict: 'VERIFIED' });
      const result = dispatchOmegaFinalProductionLiveRunbook({
        correlationId: '00000000-0000-4000-8000-000000000004',
        parameters: { ...baseParams(), terminalEvidence: { DR_VERIFIED: digest } },
      });
      expect(result.terminalState.flags['DR_VERIFIED']).toBe('NOT_CLAIMED');
      expect(
        result.terminalState.flagEvidence.find((f) => f.flag === 'DR_VERIFIED')?.evidenceStatus
      ).toBe('ATTESTATION_MISMATCH');
    });

    test('declared digest absent from the store leaves the flag NOT_CLAIMED', () => {
      const result = dispatchOmegaFinalProductionLiveRunbook({
        correlationId: '00000000-0000-4000-8000-000000000005',
        parameters: {
          ...baseParams(),
          terminalEvidence: { SECURITY_VERIFIED: 'a'.repeat(64) },
        },
      });
      expect(result.terminalState.flags['SECURITY_VERIFIED']).toBe('NOT_CLAIMED');
      expect(
        result.terminalState.flagEvidence.find((f) => f.flag === 'SECURITY_VERIFIED')
          ?.evidenceStatus
      ).toBe('EVIDENCE_NOT_FOUND');
    });

    test('tampered artifact fails closed on hash mismatch', () => {
      const digest = writeArtifact({ terminalFlag: 'CORE_VERIFIED', verdict: 'VERIFIED' });
      const file = path.join(evidenceDir, `${digest}.json`);
      fs.writeFileSync(file, Buffer.from('{"tampered":true}'));
      expect(() =>
        dispatchOmegaFinalProductionLiveRunbook({
          correlationId: '00000000-0000-4000-8000-000000000006',
          parameters: { ...baseParams(), terminalEvidence: { CORE_VERIFIED: digest } },
        })
      ).toThrow(/hash mismatch/);
    });

    test('phase evidence upgrades a phase to EVIDENCED', () => {
      const digest = writeArtifact({ phaseId: '23', verdict: 'PASS', independentlyVerified: true });
      const result = dispatchOmegaFinalProductionLiveRunbook({
        correlationId: '00000000-0000-4000-8000-000000000007',
        parameters: { ...baseParams(), phaseEvidence: { '23': digest } },
      });
      const phase = result.phases.find((p) => p.phaseId === '23');
      expect(phase?.status).toBe('EVIDENCED');
      expect(phase?.independentlyVerified).toBe(true);
      expect(result.evidencedPhaseCount).toBe(1);
    });

    test('all fifteen attesting flags claim the terminal state', () => {
      const terminalEvidence = Object.fromEntries(
        OMEGAFINAL_TERMINAL_FLAGS.map((flag) => [
          flag,
          writeArtifact({ terminalFlag: flag, verdict: 'VERIFIED' }),
        ])
      );
      const result = dispatchOmegaFinalProductionLiveRunbook({
        correlationId: '00000000-0000-4000-8000-000000000008',
        parameters: { ...baseParams(), terminalEvidence },
      });
      expect(result.terminalState.verifiedFlagCount).toBe(15);
      expect(result.terminalState.claimed).toBe(true);
    });

    test('unknown terminal flag keys are rejected', () => {
      expect(() =>
        dispatchOmegaFinalProductionLiveRunbook({
          correlationId: '00000000-0000-4000-8000-000000000009',
          parameters: {
            ...baseParams(),
            terminalEvidence: { NOT_A_FLAG: 'b'.repeat(64) },
          },
        })
      ).toThrow(/unknown flags/);
    });
  });

  describe('previously dispatcher-less registrations now dispatch', () => {
    const repoRoot = path.join(__dirname, '..', '..', '..');
    beforeEach(() => {
      process.env['REPO_ROOT'] = repoRoot;
    });
    afterEach(() => {
      delete process.env['REPO_ROOT'];
    });

    test('universal node mesh verifier is wired', () => {
      expect(index).toContain('runbookId: UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID');
      expect(index).toContain('executeUniversalNodeMeshOmegaFinalRunbook(');
      const result = executeUniversalNodeMeshOmegaFinalRunbook({
        correlationId: '00000000-0000-4000-8000-000000000010',
        parameters: {
          executionIntentObject: {
            runbookId: UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID,
            requestedAction: 'VERIFY_UNIVERSAL_NODE_MESH_PHASE_EVIDENCE',
          },
        },
      });
      expect(result.status).toBe('COMPLETED');
      expect(result.verdict).toBe('NOT_READY');
      expect(result.performsDeployment).toBe(false);
      expect(result.bindsKeys).toBe(false);
      expect(result.phases.every((phase) => phase.status === 'PENDING')).toBe(true);
      expect(result.blockers.length).toBeGreaterThan(0);
    });

    test('iolta payout verifier is wired and never executes a payout', () => {
      expect(index).toContain('runbookId: MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID');
      expect(index).toContain('executeMlgIoltaSovereignPayoutRunbook(');
      const result = executeMlgIoltaSovereignPayoutRunbook({
        correlationId: '00000000-0000-4000-8000-000000000011',
        parameters: {
          executionIntentObject: {
            runbookId: MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID,
            requestedAction: 'EVALUATE_IOLTA_PAYOUT_PREFLIGHT',
          },
        },
      });
      expect(result.status).toBe('COMPLETED');
      expect(result.preflightSatisfied).toBe(false);
      expect(result.payoutExecuted).toBe(false);
      expect(result.fundsMoved).toBe(false);
      expect(result.specStatus).toBe('PROPOSAL');
    });

    test('bridge-arena-ledgerlive verifier is wired and disabled by default', () => {
      expect(index).toContain('runbookId: BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID');
      expect(index).toContain('executeBridgeArenaLedgerLiveRunbook(');
      const result = executeBridgeArenaLedgerLiveRunbook({
        correlationId: '00000000-0000-4000-8000-000000000012',
        parameters: {
          executionIntentObject: {
            runbookId: BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID,
            requestedAction: 'VERIFY_BRIDGE_ARENA_LEDGERLIVE_STAGE_EVIDENCE',
          },
        },
      });
      expect(result.status).toBe('COMPLETED');
      expect(result.verdict).toBe('NOT_READY');
      expect(result.touchesCluster).toBe(false);
      expect(result.appliesMigration).toBe(false);
      // The deploy-critical artifacts ship in the image — resolved against
      // REPO_ROOT, which in jest is the repo root.
      const deployArtifacts = result.artifacts.filter((a) => a.path.includes('k8s.yaml'));
      expect(deployArtifacts.length).toBe(3);
    });
  });
});
