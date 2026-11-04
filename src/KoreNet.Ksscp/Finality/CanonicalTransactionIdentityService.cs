using System.Collections.Concurrent;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Finality;

/// <summary>
/// Spec §37 — correlates every identifier a payment acquires (KoreId, UETR,
/// end-to-end id, instruction id, clearing/settlement/RTGS references, journal and
/// posting ids, ledger ids, DLT tx, Service Bus / Event Grid / Event Hub / Logic App
/// references) into one canonical identity.
/// </summary>
public interface ICanonicalTransactionIdentityService
{
    Task<CanonicalTransactionIdentity> RegisterAsync(
        CanonicalTransactionIdentity identity, string correlationId, CancellationToken ct = default);
    /// <summary>Attach additional identifiers discovered downstream to the same KoreId.</summary>
    Task<CanonicalTransactionIdentity?> AmendAsync(
        string koreId, Func<CanonicalTransactionIdentity, CanonicalTransactionIdentity> amend,
        string correlationId, CancellationToken ct = default);
    /// <summary>Resolve ANY known identifier to its canonical identity.</summary>
    Task<CanonicalTransactionIdentity?> CorrelateAsync(string anyId, CancellationToken ct = default);
}

public sealed class CanonicalTransactionIdentityService : ICanonicalTransactionIdentityService
{
    private readonly ConcurrentDictionary<string, CanonicalTransactionIdentity> _byKoreId = new();
    private readonly ConcurrentDictionary<string, string> _alias = new(StringComparer.OrdinalIgnoreCase);
    private readonly IKsscpEventSink _events;

    public CanonicalTransactionIdentityService(IKsscpEventSink events) => _events = events;

    public async Task<CanonicalTransactionIdentity> RegisterAsync(
        CanonicalTransactionIdentity identity, string correlationId, CancellationToken ct = default)
    {
        _byKoreId[identity.KoreId] = identity;
        foreach (var (_, value) in identity.AllIds())
            _alias[value] = identity.KoreId;

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.PaymentCreated,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["koreId"] = identity.KoreId }
        }, ct);
        return identity;
    }

    public async Task<CanonicalTransactionIdentity?> AmendAsync(
        string koreId, Func<CanonicalTransactionIdentity, CanonicalTransactionIdentity> amend,
        string correlationId, CancellationToken ct = default)
    {
        if (!_byKoreId.TryGetValue(koreId, out var existing))
            return null;
        var amended = amend(existing) with { KoreId = koreId };
        _byKoreId[koreId] = amended;
        foreach (var (_, value) in amended.AllIds())
            _alias[value] = koreId;
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = "KRPT.IDENTITY.CORRELATED",
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["koreId"] = koreId }
        }, ct);
        return amended;
    }

    public Task<CanonicalTransactionIdentity?> CorrelateAsync(string anyId, CancellationToken ct = default)
    {
        if (_alias.TryGetValue(anyId, out var koreId) && _byKoreId.TryGetValue(koreId, out var id))
            return Task.FromResult<CanonicalTransactionIdentity?>(id);
        if (_byKoreId.TryGetValue(anyId, out var direct))
            return Task.FromResult<CanonicalTransactionIdentity?>(direct);
        return Task.FromResult<CanonicalTransactionIdentity?>(null);
    }
}
