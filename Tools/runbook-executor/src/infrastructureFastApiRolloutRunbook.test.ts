import { runAsyncProcess } from './asyncProcess';
import {
  dispatchInfrastructureFastApiRolloutRunbook,
  INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
} from './infrastructureFastApiRolloutRunbook';

jest.mock('./asyncProcess', () => ({ runAsyncProcess: jest.fn() }));

const image = `korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi@sha256:${'a'.repeat(64)}`;
const rollbackImage = `korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi@sha256:${'b'.repeat(64)}`;
const intent = {
  runbookId: INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
  requestedAction: 'DEPLOY_DEFAULT_KORENET_INFRASTRUCTURE_FASTAPI',
  verificationOnly: false,
};
const completed = (body: unknown = {}) => ({
  status: 'COMPLETED' as const,
  exitCode: 0,
  stdoutTail: JSON.stringify(body),
  stderrTail: '',
});
const deployment = (currentImage: string, healthy: boolean) => ({
  spec: {
    replicas: 2,
    template: { spec: { containers: [{ name: 'korenet-infrastructure-fastapi', image: currentImage }] } },
  },
  status: {
    updatedReplicas: healthy ? 2 : 1,
    readyReplicas: 2,
    availableReplicas: 2,
  },
});

function readyPods() {
  return {
    items: [{
      status: {
        conditions: [{ type: 'Ready', status: 'True' }],
        containerStatuses: [{
          name: 'korenet-infrastructure-fastapi',
          ready: true,
          imageID: rollbackImage,
        }],
      },
    }],
  };
}

describe('infrastructure FastAPI rollout runbook', () => {
  afterEach(() => {
    jest.restoreAllMocks();
    jest.resetAllMocks();
  });

  test('accepts only immutable service-specific ACR digests', async () => {
    const result = await dispatchInfrastructureFastApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID}`,
      INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
      { image: 'korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:latest', rollbackImage, executionIntentObject: intent },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
    expect(runAsyncProcess).not.toHaveBeenCalled();
  });

  test('rejects a mismatched execution intent', async () => {
    const result = await dispatchInfrastructureFastApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID}`,
      INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: { ...intent, requestedAction: 'DEPLOY_OTHER' } },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject mismatch');
    expect(runAsyncProcess).not.toHaveBeenCalled();
  });

  test('completes after exact-target rollout and health verification', async () => {
    const process = jest.mocked(runAsyncProcess);
    process
      .mockResolvedValueOnce(completed(readyPods()))
      .mockResolvedValueOnce(completed(deployment(rollbackImage, true)))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed(deployment(image, true)));
    jest.spyOn(globalThis, 'fetch').mockResolvedValueOnce(new Response('{"status":"healthy"}', { status: 200 }));

    const result = await dispatchInfrastructureFastApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID}`,
      INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: intent, rollbackOnFailure: true, execute: true, proposedHealthTimeoutSeconds: 300 },
    );

    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('replicasHealthy=true');
    expect(process).toHaveBeenCalledTimes(6);
    expect(process.mock.calls[2][1]).toContain('--dry-run=server');
    expect(process.mock.calls[4][1]).toContain('--timeout=300s');
  });

  test('automatically restores the attested image when replica health fails', async () => {
    const process = jest.mocked(runAsyncProcess);
    const fetchMock = jest.spyOn(globalThis, 'fetch');
    process
      .mockResolvedValueOnce(completed(readyPods()))
      .mockResolvedValueOnce(completed(deployment(rollbackImage, true)))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed(deployment(image, false)))
      .mockResolvedValueOnce(completed())
      .mockResolvedValueOnce(completed());

    const result = await dispatchInfrastructureFastApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID}`,
      INFRASTRUCTURE_FASTAPI_ROLLOUT_RUNBOOK_ID,
      { image, rollbackImage, executionIntentObject: intent, rollbackOnFailure: true, execute: true },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stdoutTail).toContain('"rollbackRollout":"COMPLETED"');
    const rollbackArgs = process.mock.calls[6][1];
    const rollbackPatch = JSON.parse(rollbackArgs[rollbackArgs.indexOf('--patch') + 1]);
    expect(rollbackPatch.spec.template.spec.containers[0]).toEqual({
      name: 'korenet-infrastructure-fastapi',
      image: rollbackImage,
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
