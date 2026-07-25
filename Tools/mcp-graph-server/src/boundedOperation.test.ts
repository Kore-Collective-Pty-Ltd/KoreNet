import { runWithDeadline } from './boundedOperation';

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
});