import fs from 'fs';
import path from 'path';
import { investecPbDiagnosticRolloutRegistration, INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID,
  INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT } from './investecPbDiagnosticRolloutRegistration';

const root = path.resolve(__dirname, '../../..');
const read = (relative: string) => fs.readFileSync(path.join(root, relative), 'utf8');

describe('fixed-target Investec diagnostic registration', () => {
  test('requires literal enablement and preserves every executor gate', () => {
    for (const value of [undefined, 'false', '1', 'TRUE']) {
      expect(investecPbDiagnosticRolloutRegistration({
        RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT: value,
      }).disabledForExecution).toBe(true);
    }
    expect(investecPbDiagnosticRolloutRegistration({
      RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT: 'true',
    })).toMatchObject({
      disabledForExecution: false, pnrPreflightRequired: true,
      approvalEnvelopeRequired: true, durableNonceRequired: true,
      executionIntentRequired: true, movesMoney: false, setsCustomerVisible: false,
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID}`,
    });
  });

  test('wires both catalogs and only the explicit asynchronous dispatcher', () => {
    const source = read('Tools/runbook-executor/src/index.ts');
    expect(source.match(/\.\.\.investecPbDiagnosticRolloutRegistration\(\)/g)).toHaveLength(2);
    expect(source).toContain('runbookId === INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID');
    expect(source).toContain(
      'INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT, corrId, confirmationPhrase, runbookId, parameters');
    expect(source).toContain('await dispatchSimplePythonRunbookAsync(');
  });

  test('packages the adapter, shared helper, fixed specification and image evidence', () => {
    for (const file of ['Tools/runbook-executor/Dockerfile',
      'Scripts/deploy/stage-runbook-executor-context.ps1']) {
      const source = read(file);
      expect(source).toContain(INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT);
      expect(source).toContain('Scripts/rb_gadget_portal_rollout_001.py');
      expect(source).toContain(`config/runbooks/${INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID}.yaml`);
      expect(source).toContain('config/releases/investec-pb-diagnostic.v1.json');
    }
    const spec = read(`config/runbooks/${INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID}.yaml`);
    expect(spec).toContain('liveHandlerPublished: true');
    expect(spec).toContain('persistAccountDetails: false');
    expect(investecPbDiagnosticRolloutRegistration({}).requiredParams)
      .toContain('verificationReceiptSha256');
  });

  test('isolates publication from unrelated source and preserves the live base', () => {
    const overlay = read('Tools/runbook-executor/runtime/InvestecDiagnosticOverlay.Dockerfile');
    expect(overlay).toContain('sha256:0509efe0f61dcaf1ae0e96e0bd0f89f8c57e98de794629260f3e4ccac8718b8c AS baseline');
    expect(overlay).toContain('InvestecDiagnostic');
    expect(overlay).toContain('originalControllerRecoverableByteForByte');
    expect(overlay).toContain('sharedGateLogicModified,false');
    expect(overlay).toContain('ENV RUNBOOK_ENABLE_INVESTEC_PB_DIAGNOSTIC_ROLLOUT=true');
    expect(overlay).not.toContain('COPY Tools/runbook-executor/src/');
    expect(read('Tools/runbook-executor/runtime/prepareIngressAtomicRegistration.cjs'))
      .toContain("runbook: 'RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001'");
  });
});
