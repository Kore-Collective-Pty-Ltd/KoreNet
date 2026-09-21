import { withDeadline } from './withDeadline';

describe('error routing deadline', () => {
  beforeEach(() => jest.useFakeTimers());
  afterEach(() => jest.useRealTimers());

  it('returns even when publication or sender cleanup never resolves', async () => {
    const result = withDeadline(() => new Promise<void>(() => undefined), 5000);
    const assertion = expect(result).rejects.toThrow('Error routing deadline exceeded');
    await jest.advanceTimersByTimeAsync(5000);
    await assertion;
    expect(jest.getTimerCount()).toBe(0);
  });

  it('preserves successful publication and clears its deadline', async () => {
    await expect(withDeadline(async () => 'published', 5000)).resolves.toBe('published');
    expect(jest.getTimerCount()).toBe(0);
  });

  it('preserves an immediate routing failure', async () => {
    await expect(withDeadline(async () => { throw new Error('publish failed'); }, 5000)).rejects.toThrow('publish failed');
    expect(jest.getTimerCount()).toBe(0);
  });

  it('handles a rejection after the response deadline', async () => {
    let rejectOperation!: (reason: Error) => void;
    const result = withDeadline(() => new Promise<void>((_resolve, reject) => { rejectOperation = reject; }), 5000);
    const assertion = expect(result).rejects.toThrow('Error routing deadline exceeded');
    await jest.advanceTimersByTimeAsync(5000);
    await assertion;
    rejectOperation(new Error('late failure'));
    await Promise.resolve();
    expect(jest.getTimerCount()).toBe(0);
  });
});