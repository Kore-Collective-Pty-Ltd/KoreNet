namespace SATOSHI.Settlement.Core.Services;

/// <summary>
/// Process-local writer lock for single-replica or dev deployments.
/// </summary>
public sealed class InProcessSatoshiSettlementLock : ISatoshiSettlementLock
{
    private readonly SemaphoreSlim _semaphore = new(1, 1);

    public async Task<IAsyncDisposable> AcquireAsync(CancellationToken cancellationToken = default)
    {
        await _semaphore.WaitAsync(cancellationToken);
        return new Releaser(_semaphore);
    }

    private sealed class Releaser : IAsyncDisposable
    {
        private readonly SemaphoreSlim _semaphore;
        private int _released;

        public Releaser(SemaphoreSlim semaphore) => _semaphore = semaphore;

        public ValueTask DisposeAsync()
        {
            if (Interlocked.Exchange(ref _released, 1) == 0)
                _semaphore.Release();
            return ValueTask.CompletedTask;
        }
    }
}
