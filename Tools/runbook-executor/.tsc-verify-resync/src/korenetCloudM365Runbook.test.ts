import {
  dispatchKoreNetCloudM365Runbook,
  KORENET_CLOUD_M365_RUNBOOK_ID,
} from './korenetCloudM365Runbook';

const validParameters = {
  vipImage: `korenetsacr.azurecr.io/vip-portal-frontend@sha256:${'a'.repeat(64)}`,
  ingressManifestSha256: 'b'.repeat(64),
  executionIntentObject: {
    runbookId: KORENET_CLOUD_M365_RUNBOOK_ID,
    requestedAction: 'ISOLATE_VIP_PORTAL_ON_KORENET_CLOUD_M365',
    verificationOnly: false,
  },
};

describe('KoreNet cloud M365 rollout adapter', () => {
  test('rejects floating VIP images before dispatch', () => {
    const result = dispatchKoreNetCloudM365Runbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${KORENET_CLOUD_M365_RUNBOOK_ID}`,
      KORENET_CLOUD_M365_RUNBOOK_ID,
      { ...validParameters, vipImage: 'korenetsacr.azurecr.io/vip-portal-frontend:latest' },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects a mismatched execution intent before dispatch', () => {
    const result = dispatchKoreNetCloudM365Runbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${KORENET_CLOUD_M365_RUNBOOK_ID}`,
      KORENET_CLOUD_M365_RUNBOOK_ID,
      {
        ...validParameters,
        executionIntentObject: { ...validParameters.executionIntentObject, requestedAction: 'OTHER' },
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('requestedAction');
  });
});
