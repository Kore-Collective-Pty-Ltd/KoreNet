namespace SATOSHI.Settlement.Core.Services;

/// <summary>
/// Single-writer coordination for SATOSHI settlement mutations across replicas.
/// </summary>
public interface ISatoshiSettlementLock
{
    Task<IAsyncDisposable> AcquireAsync(CancellationToken cancellationToken = default);
}
