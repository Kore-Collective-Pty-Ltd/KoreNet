import { runWithDeadline, DeadlineExceededError } from './boundedOperation';

describe('runWithDeadline', () => {
  it('returns a completed operation', async () => {
    await expect(runWithDeadline(Promise.resolve('ok'), 100, 'Teams post')).resolves.toBe('ok');
  });

  it('fails within the configured deadline instead of leaving the MCP call hanging', async () => {
    jest.useFakeTimers();
    const pending = new Promise<never>(() => undefined);
    const result = runWithDeadline(pending, 5000, 'Teams post');
    const rejection = expect(result).rejects.toThrow('Teams post timed out after 5000ms');
    await jest.advanceTimersByTimeAsync(5000);
    await rejection;
    jest.useRealTimers();
  });

  it('rejects with DeadlineExceededError carrying the operation and bound', async () => {
    jest.useFakeTimers();
    const pending = new Promise<never>(() => undefined);
    const settled = runWithDeadline(pending, 1500, 'msgraph.listSubscriptions').catch(
      (e: unknown) => e,
    );
    await jest.advanceTimersByTimeAsync(1500);
    const err = (await settled) as DeadlineExceededError;
    expect(err).toBeInstanceOf(DeadlineExceededError);
    expect(err.name).toBe('DeadlineExceededError');
    expect(err.operation).toBe('msgraph.listSubscriptions');
    expect(err.timeoutMs).toBe(1500);
    jest.useRealTimers();
  });

  it('propagates the original rejection when the operation fails before the deadline', async () => {
    await expect(
      runWithDeadline(Promise.reject(new Error('graph 403')), 5000, 'op'),
    ).rejects.toThrow('graph 403');
  });

  it('does not fire the watchdog after the operation already resolved', async () => {
    jest.useFakeTimers();
    await expect(runWithDeadline(Promise.resolve('done'), 10_000, 'op')).resolves.toBe('done');
    await jest.advanceTimersByTimeAsync(20_000);
    jest.useRealTimers();
  });
});