// ISatoshiSettlementStore.cs
// Version 7.7.7 - S.A.T.O.S.H.I. Settlement Engine
// Persistent storage abstraction for settlement transactions and idempotency cache.

using SATOSHI.Settlement.Core.Domain;

namespace SATOSHI.Settlement.Core.Services;

/// <summary>
/// Persistent store for S.A.T.O.S.H.I. settlement transactions and idempotency entries.
/// Implementations must be scoped (EF Core) or singleton with explicit connection management.
/// </summary>
public interface ISatoshiSettlementStore
{
    // ── Transaction CRUD ──────────────────────────────────────────────────────

    Task<SatoshiSettlementTransaction?> GetByTransactionIdAsync(string transactionId, CancellationToken ct = default);
    Task<SatoshiSettlementTransaction?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default);
    Task UpsertAsync(SatoshiSettlementTransaction transaction, CancellationToken ct = default);
    Task<IReadOnlyList<SatoshiSettlementTransaction>> ListByKoreIdAsync(string koreId, CancellationToken ct = default);

    // ── Idempotency cache ─────────────────────────────────────────────────────

    /// <summary>Returns null if no cached result exists for this key.</summary>
    Task<string?> GetCachedResultAsync(string cacheKey, CancellationToken ct = default);

    /// <summary>Persists the result JSON for the given idempotency key.</summary>
    Task SetCachedResultAsync(string cacheKey, string resultJson, CancellationToken ct = default);
}
