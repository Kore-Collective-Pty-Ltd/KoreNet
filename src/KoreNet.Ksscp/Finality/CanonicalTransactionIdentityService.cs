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
    private readonly object _identityLock = new();

    public CanonicalTransactionIdentityService(IKsscpEventSink events) => _events = events;

    public async Task<CanonicalTransactionIdentity> RegisterAsync(
        CanonicalTransactionIdentity identity, string correlationId, CancellationToken ct = default)
    {
        lock (_identityLock)
        {
            if (string.IsNullOrWhiteSpace(identity.KoreId))
                throw new InvalidOperationException("Canonical KoreId is required.");
            if (_byKoreId.TryGetValue(identity.KoreId, out var prior) && prior != identity)
                throw new InvalidOperationException("Canonical identity already exists; use a non-destructive amendment.");
            ValidateAliases(identity);
            _byKoreId[identity.KoreId] = identity;
            foreach (var (_, value) in identity.AllIds())
                _alias[value] = identity.KoreId;
        }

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
        CanonicalTransactionIdentity amended;
        lock (_identityLock)
        {
            if (!_byKoreId.TryGetValue(koreId, out var existing))
                return null;
            amended = amend(existing);
            if (!StringComparer.Ordinal.Equals(amended.KoreId, koreId))
                throw new InvalidOperationException("Canonical KoreId cannot change.");
            var nextIds = amended.AllIds().ToDictionary(x => x.Field, x => x.Value);
            foreach (var (field, value) in existing.AllIds())
                if (!nextIds.TryGetValue(field, out var next) ||
                    !StringComparer.Ordinal.Equals(value, next))
                    throw new InvalidOperationException($"Existing canonical identifier {field} cannot change.");
            ValidateAliases(amended);
            _byKoreId[koreId] = amended;
            foreach (var (_, value) in amended.AllIds())
                _alias[value] = koreId;
        }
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
        lock (_identityLock)
        {
            if (_alias.TryGetValue(anyId, out var koreId) && _byKoreId.TryGetValue(koreId, out var id))
                return Task.FromResult<CanonicalTransactionIdentity?>(id);
            if (_byKoreId.TryGetValue(anyId, out var direct))
                return Task.FromResult<CanonicalTransactionIdentity?>(direct);
            return Task.FromResult<CanonicalTransactionIdentity?>(null);
        }
    }
    private void ValidateAliases(CanonicalTransactionIdentity identity)
    {
        foreach (var (_, value) in identity.AllIds())
        {
            if (string.IsNullOrWhiteSpace(value))
                throw new InvalidOperationException("Blank canonical identifier is not permitted.");
            if (_alias.TryGetValue(value, out var owner) &&
                !StringComparer.Ordinal.Equals(owner, identity.KoreId))
                throw new InvalidOperationException("Canonical identifier already belongs to another transaction.");
        }
    }

}


/// <summary>Tenant-scoped, versioned identity index. A single registry version
/// commits both canonical identity and aliases, so competing writers cannot
/// independently claim the same alias. A stale write fails without mutation.</summary>
public sealed class MssqlCanonicalTransactionIdentityService : ICanonicalTransactionIdentityService
{
    public sealed record IdentitySnapshot(CanonicalTransactionIdentity[] Items);
    private const string IndexId = "canonical-index-v1";
    private readonly KoreNet.Ksscp.Persistence.MssqlKsscpRegistry<IdentitySnapshot> _store;

    public MssqlCanonicalTransactionIdentityService(
        KoreNet.Ksscp.Persistence.MssqlKsscpRegistryFactory factory, IKsscpEventSink events)
    {
        _store = (KoreNet.Ksscp.Persistence.MssqlKsscpRegistry<IdentitySnapshot>)
            factory.Create<IdentitySnapshot>("canonical-transaction-index", events, "KRPT.IDENTITY.CORRELATED");
    }

    private static Dictionary<string, CanonicalTransactionIdentity> Index(
        IEnumerable<CanonicalTransactionIdentity> items)
    {
        var result = new Dictionary<string, CanonicalTransactionIdentity>(StringComparer.OrdinalIgnoreCase);
        var koreIds = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var item in items)
        {
            if (string.IsNullOrWhiteSpace(item.KoreId) || !koreIds.Add(item.KoreId))
                throw new InvalidOperationException("Invalid or duplicate canonical identity.");
            foreach (var (_, alias) in item.AllIds())
            {
                if (string.IsNullOrWhiteSpace(alias))
                    throw new InvalidOperationException("Blank canonical identifier is not permitted.");
                if (result.TryGetValue(alias, out var prior) && prior.KoreId != item.KoreId)
                    throw new InvalidOperationException("Canonical identifier already belongs to another transaction.");
                result[alias] = item;
            }
        }
        return result;
    }

    private async Task<IdentitySnapshot?> ReadAsync(CancellationToken ct)
    {
        var snapshot = await _store.GetAsync(IndexId, ct);
        if (snapshot is not null)
            _ = Index(snapshot.Items);
        return snapshot;
    }

    private async Task WriteAsync(IdentitySnapshot? prior, CanonicalTransactionIdentity[] items,
        string correlationId, CancellationToken ct)
    {
        _ = Index(items);
        var next = new IdentitySnapshot(items);
        if (prior is null)
            await _store.PutAsync(IndexId, next, correlationId, ct);
        else
            await _store.ReplaceAsync(IndexId, prior, next, correlationId, ct);
    }

    public async Task<CanonicalTransactionIdentity> RegisterAsync(CanonicalTransactionIdentity identity,
        string correlationId, CancellationToken ct = default)
    {
        var snapshot = await ReadAsync(ct);
        var items = snapshot?.Items ?? Array.Empty<CanonicalTransactionIdentity>();
        var existing = items.SingleOrDefault(x =>
            StringComparer.OrdinalIgnoreCase.Equals(x.KoreId, identity.KoreId));
        if (existing is not null)
        {
            if (existing != identity)
                throw new InvalidOperationException("Canonical identity already exists; use a non-destructive amendment.");
            return existing;
        }
        await WriteAsync(snapshot, items.Append(identity).ToArray(), correlationId, ct);
        return identity;
    }

    public async Task<CanonicalTransactionIdentity?> AmendAsync(string koreId,
        Func<CanonicalTransactionIdentity, CanonicalTransactionIdentity> amend,
        string correlationId, CancellationToken ct = default)
    {
        var snapshot = await ReadAsync(ct);
        if (snapshot is null) return null;
        var existing = snapshot.Items.SingleOrDefault(x => x.KoreId == koreId);
        if (existing is null) return null;
        var next = amend(existing);
        var nextIds = next.AllIds().ToDictionary(x => x.Field, x => x.Value);
        foreach (var (field, value) in existing.AllIds())
            if (!nextIds.TryGetValue(field, out var replacement) ||
                !StringComparer.Ordinal.Equals(value, replacement))
                throw new InvalidOperationException($"Existing canonical identifier {field} cannot change.");
        if (next == existing) return existing;
        await WriteAsync(snapshot, snapshot.Items.Select(x => x.KoreId == koreId ? next : x).ToArray(),
            correlationId, ct);
        return next;
    }

    public async Task<CanonicalTransactionIdentity?> CorrelateAsync(string anyId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(anyId)) return null;
        var snapshot = await ReadAsync(ct);
        if (snapshot is null) return null;
        return Index(snapshot.Items).TryGetValue(anyId, out var identity) ? identity : null;
    }
}
