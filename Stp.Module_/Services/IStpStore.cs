using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Persistence for canonical transfers and idempotency. The store MUST persist
/// the transfer before any external submission, and MUST make idempotent claim
/// atomic under concurrency (one winner per idempotencyKey).
/// </summary>
public interface IStpStore
{
    /// <summary>
    /// Atomically register a transfer by idempotency key. Returns (record, created).
    /// When created=false the existing record is returned and the caller MUST NOT
    /// execute a new economic transfer.
    /// </summary>
    Task<(TransferRecord Record, bool Created)> ClaimByIdempotencyKeyAsync(
        CanonicalTransfer transfer, CancellationToken ct);

    Task<TransferRecord?> GetByPaymentIdAsync(string paymentId, CancellationToken ct);
    Task<TransferRecord?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct);

    /// <summary>Transition state; throws on illegal transition.</summary>
    Task TransitionAsync(string paymentId, string toState, CancellationToken ct);

    /// <summary>Attach selected rail/provider + attempt evidence.</summary>
    Task RecordRouteAsync(string paymentId, string rail, string provider, CancellationToken ct);

    Task RecordExternalReferenceAsync(string paymentId, string externalRef, CancellationToken ct);

    /// <summary>Settlement records written for a payment — used to prove single execution.</summary>
    /// <summary>List paymentIds currently in a given state (reconciliation scan).</summary>
    Task<IReadOnlyList<string>> ListByStateAsync(string state, int maxResults, CancellationToken ct);
    Task<IReadOnlyList<string>> GetSettlementRecordIdsAsync(string paymentId, CancellationToken ct);
    Task AddSettlementRecordIdAsync(string paymentId, string recordId, CancellationToken ct);

    /// <summary>
    /// Record a bank-side settlement operation payload (presettlement, bank ack,
    /// orchestration manifest, bank credit, presettlement release). One current
    /// record per (paymentId, opKind) — upsert semantics, durable evidence.
    /// </summary>
    Task RecordSettlementOpAsync(string paymentId, string opKind, string payloadJson, CancellationToken ct);

    /// <summary>Read a settlement op payload, or null when absent.</summary>
    Task<string?> GetSettlementOpAsync(string paymentId, string opKind, CancellationToken ct);
}

public sealed class TransferRecord
{
    public required CanonicalTransfer Transfer { get; init; }
    public string State { get; set; } = StpStates.RECEIVED;
    public string? SelectedRail { get; set; }
    public string? SelectedProvider { get; set; }
    public string? ExternalReference { get; set; }
    public List<string> SettlementRecordIds { get; } = new();
    public DateTimeOffset CreatedAtUtc { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset UpdatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Reference in-memory store. Production swaps this for the durable store;
/// the contract (atomic claim, persist-before-submit) is identical.
/// </summary>
public sealed class InMemoryStpStore : IStpStore
{
    private readonly object _lock = new();
    private readonly Dictionary<string, TransferRecord> _byIdempotencyKey = new(StringComparer.Ordinal);
    private readonly Dictionary<string, TransferRecord> _byPaymentId = new(StringComparer.Ordinal);
    private readonly Dictionary<(string PaymentId, string OpKind), string> _settlementOps = new();

    public Task<(TransferRecord Record, bool Created)> ClaimByIdempotencyKeyAsync(
        CanonicalTransfer transfer, CancellationToken ct)
    {
        lock (_lock)
        {
            if (_byIdempotencyKey.TryGetValue(transfer.IdempotencyKey, out var existing))
                return Task.FromResult((existing, false));

            var record = new TransferRecord { Transfer = transfer };
            _byIdempotencyKey[transfer.IdempotencyKey] = record;
            _byPaymentId[transfer.PaymentId] = record;
            return Task.FromResult((record, true));
        }
    }

    public Task<TransferRecord?> GetByPaymentIdAsync(string paymentId, CancellationToken ct)
    {
        lock (_lock)
            return Task.FromResult(_byPaymentId.TryGetValue(paymentId, out var r) ? r : null);
    }

    public Task<TransferRecord?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct)
    {
        lock (_lock)
            return Task.FromResult(_byIdempotencyKey.TryGetValue(idempotencyKey, out var r) ? r : null);
    }

    public Task TransitionAsync(string paymentId, string toState, CancellationToken ct)
    {
        lock (_lock)
        {
            if (!_byPaymentId.TryGetValue(paymentId, out var r))
                throw new InvalidOperationException($"transfer '{paymentId}' not found");
            if (!StpStates.CanTransition(r.State, toState))
                throw new InvalidOperationException(
                    $"illegal transition {r.State} -> {toState} for transfer '{paymentId}'");
            r.State = toState;
            r.Transfer.State = toState;
            r.UpdatedAtUtc = DateTimeOffset.UtcNow;
        }
        return Task.CompletedTask;
    }

    public Task RecordRouteAsync(string paymentId, string rail, string provider, CancellationToken ct)
    {
        lock (_lock)
        {
            if (!_byPaymentId.TryGetValue(paymentId, out var r))
                throw new InvalidOperationException($"transfer '{paymentId}' not found");
            r.SelectedRail = rail;
            r.SelectedProvider = provider;
            r.Transfer.SelectedRail = rail;
            r.Transfer.SelectedProvider = provider;
            r.Transfer.RouteAttempts.Add(new RouteAttempt { Rail = rail, Provider = provider });
            r.UpdatedAtUtc = DateTimeOffset.UtcNow;
        }
        return Task.CompletedTask;
    }

    public Task RecordExternalReferenceAsync(string paymentId, string externalRef, CancellationToken ct)
    {
        lock (_lock)
        {
            if (!_byPaymentId.TryGetValue(paymentId, out var r))
                throw new InvalidOperationException($"transfer '{paymentId}' not found");
            r.ExternalReference = externalRef;
            r.Transfer.ExternalReference = externalRef;
            r.UpdatedAtUtc = DateTimeOffset.UtcNow;
        }
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<string>> ListByStateAsync(string state, int maxResults, CancellationToken ct)
    {
        var ids = _byPaymentId.Values
            .Where(r => string.Equals(r.State, state, StringComparison.Ordinal))
            .OrderBy(r => r.UpdatedAtUtc)
            .Take(maxResults)
            .Select(r => r.Transfer.PaymentId)
            .ToList();
        return Task.FromResult<IReadOnlyList<string>>(ids);
    }

    public Task<IReadOnlyList<string>> GetSettlementRecordIdsAsync(string paymentId, CancellationToken ct)
    {
        lock (_lock)
            return Task.FromResult<IReadOnlyList<string>>(
                _byPaymentId.TryGetValue(paymentId, out var r) ? r.SettlementRecordIds.ToList() : []);
    }

    public Task AddSettlementRecordIdAsync(string paymentId, string recordId, CancellationToken ct)
    {
        lock (_lock)
        {
            if (_byPaymentId.TryGetValue(paymentId, out var r) &&
                !r.SettlementRecordIds.Contains(recordId))
                r.SettlementRecordIds.Add(recordId);
        }
        return Task.CompletedTask;
    }

    public Task RecordSettlementOpAsync(string paymentId, string opKind, string payloadJson, CancellationToken ct)
    {
        lock (_lock) _settlementOps[(paymentId, opKind)] = payloadJson;
        return Task.CompletedTask;
    }

    public Task<string?> GetSettlementOpAsync(string paymentId, string opKind, CancellationToken ct)
    {
        lock (_lock)
            return Task.FromResult(_settlementOps.TryGetValue((paymentId, opKind), out var json) ? json : null);
    }
}
