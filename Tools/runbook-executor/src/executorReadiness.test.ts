import { createExecutorReadiness, ReadinessResult } from './executorReadiness';

function deferred() {
  let resolve!: () => void;
  let reject!: (error: Error) => void;
  const promise = new Promise<void>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

function dependencies() {
  return {
    correlationId: jest.fn(() => 'correlation'),
    configuration: jest.fn(async (): Promise<void> => undefined),
    approvalReplay: jest.fn(async (): Promise<void> => undefined),
    persistence: jest.fn(async (): Promise<void> => undefined),
    reportFailure: jest.fn(async (_result: ReadinessResult): Promise<void> => undefined),
    reportDeliveryFailure: jest.fn(),
    budgetMs: 750,
    cacheMs: 5_000,
  };
}

describe('bounded fail-closed executor readiness', () => {
  beforeEach(() => jest.useFakeTimers());
  afterEach(() => jest.useRealTimers());

  it('requires every dependency to pass and caches a bounded result', async () => {
    const deps = dependencies();
    const check = createExecutorReadiness(deps);
    expect(await check()).toEqual({ ready: true, correlationId: 'correlation' });
    await check();
    expect(deps.persistence).toHaveBeenCalledTimes(1);
    await jest.advanceTimersByTimeAsync(5_001);
    await check();
    expect(deps.persistence).toHaveBeenCalledTimes(2);
  });

  it('returns dependency failure without awaiting EventBus or Teams delivery', async () => {
    const deps = dependencies();
    const delivery = deferred();
    deps.persistence.mockRejectedValue(new Error('database unavailable'));
    deps.reportFailure.mockImplementation(() => delivery.promise);
    const check = createExecutorReadiness(deps);
    const result = await check();
    expect(result).toMatchObject({ ready: false, failedStage: 'executor-persistence', failure: 'dependency-failed' });
    expect(deps.reportFailure).toHaveBeenCalledTimes(1);
    expect(jest.getTimerCount()).toBe(0);
    delivery.resolve();
  });

  it('coalesces concurrent checks and does not retry a hung SDK operation', async () => {
    const deps = dependencies();
    const stalled = deferred();
    deps.approvalReplay.mockImplementation(() => stalled.promise);
    const check = createExecutorReadiness(deps);
    const first = check();
    expect(check()).toBe(first);
    let settled = false;
    void first.then(() => { settled = true; });
    await jest.advanceTimersByTimeAsync(749);
    expect(settled).toBe(false);
    await jest.advanceTimersByTimeAsync(1);
    expect(await first).toMatchObject({ ready: false, failedStage: 'approval-replay', failure: 'deadline-exceeded' });
    await jest.advanceTimersByTimeAsync(30_000);
    expect(check()).toBe(first);
    expect(deps.approvalReplay).toHaveBeenCalledTimes(1);
    expect(deps.reportFailure).toHaveBeenCalledTimes(1);
    stalled.resolve();
    await jest.advanceTimersByTimeAsync(0);
    expect(deps.persistence).not.toHaveBeenCalled();
  });

  it('does not convert late success into readiness and recovers with a fresh probe', async () => {
    const deps = dependencies();
    const stalled = deferred();
    deps.persistence.mockImplementationOnce(() => stalled.promise);
    const check = createExecutorReadiness(deps);
    const first = check();
    await jest.advanceTimersByTimeAsync(750);
    expect((await first).ready).toBe(false);
    stalled.resolve();
    await jest.advanceTimersByTimeAsync(0);
    expect((await check()).ready).toBe(false);
    await jest.advanceTimersByTimeAsync(5_001);
    expect((await check()).ready).toBe(true);
    expect(deps.persistence).toHaveBeenCalledTimes(2);
  });

  it('handles a late rejection without an unhandled rejection or duplicate failure event', async () => {
    const deps = dependencies();
    const stalled = deferred();
    deps.persistence.mockImplementationOnce(() => stalled.promise);
    const check = createExecutorReadiness(deps);
    const first = check();
    await jest.advanceTimersByTimeAsync(750);
    await first;
    stalled.reject(new Error('late transport error'));
    await jest.advanceTimersByTimeAsync(0);
    expect(deps.reportFailure).toHaveBeenCalledTimes(1);
  });

  it('reports alert delivery errors without changing dependency failure to success', async () => {
    const deps = dependencies();
    deps.configuration.mockRejectedValue(new Error('missing config'));
    deps.reportFailure.mockRejectedValue(new Error('bus unavailable'));
    const result = await createExecutorReadiness(deps)();
    await jest.advanceTimersByTimeAsync(0);
    expect(result).toMatchObject({ ready: false, failedStage: 'configuration' });
    expect(deps.approvalReplay).not.toHaveBeenCalled();
    expect(deps.reportDeliveryFailure).toHaveBeenCalledWith(result);
  });

  it('rejects deadlines that cannot finish inside the existing kubelet timeout', () => {
    expect(() => createExecutorReadiness({ ...dependencies(), budgetMs: 61_000 })).toThrow();
  });
});
