import fs from 'node:fs';
import path from 'node:path';
import {
  OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
  OMEGAFINAL_PHASES,
  OMEGAFINAL_SOURCE_DOCUMENT,
  OMEGAFINAL_TERMINAL_FLAGS,
  verifyOmegaFinalProductionLiveDocument,
} from './omegaFinalProductionLiveRunbookHandler';
import { dispatchOmegaFinalProductionLiveRunbook } from './omegaFinalProductionLiveRunbookController';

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
});
