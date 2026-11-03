using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Events;

namespace KoreNet.Qgm.Identity;

/// <summary>
/// Spec §2–§3, §29 — registry binding scoped external identifiers (facets) to a
/// canonical KoreID, and minting scoped pseudonymous aliases. Facets never become
/// competing root identities: resolution is always external → canonical KoreID.
/// In-memory reference implementation; hosts may swap a durable store behind the
/// same interface.
/// </summary>
public interface IKoreIdFacetRegistry
{
    Task RegisterKoreIdAsync(string koreId, string subjectType, string correlationId, CancellationToken ct = default);
    Task<KoreIdFacet> RegisterFacetAsync(KoreIdFacet facet, string correlationId, CancellationToken ct = default);
    Task<bool> RevokeFacetAsync(string facetId, string reason, string correlationId, CancellationToken ct = default);
    Task<string?> ResolveKoreIdAsync(KoreIdFacetType facetType, string facetValue, CancellationToken ct = default);
    Task<IReadOnlyList<KoreIdFacet>> FacetsForAsync(string koreId, CancellationToken ct = default);
    Task<KoreIdAlias> CreateScopedAliasAsync(string koreId, string scope, TimeSpan? lifetime, string correlationId, CancellationToken ct = default);
    /// <summary>Resolve a scoped alias back to the canonical KoreID. Registry-internal only.</summary>
    Task<string?> ResolveAliasAsync(string aliasKoreId, string scope, CancellationToken ct = default);
}

public sealed class KoreIdFacetRegistry : IKoreIdFacetRegistry
{
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<string, string> _koreIds = new(); // koreId -> subjectType
    private readonly ConcurrentDictionary<string, KoreIdFacet> _facets = new();
    private readonly ConcurrentDictionary<(KoreIdFacetType, string), string> _facetIndex = new(); // (type,value) -> koreId
    private readonly ConcurrentDictionary<string, List<string>> _facetsByKoreId = new();
    private readonly ConcurrentDictionary<(string, string), KoreIdAlias> _aliases = new(); // (canonical,scope) -> alias
    private readonly ConcurrentDictionary<string, KoreIdAlias> _aliasIndex = new(); // aliasId -> alias

    public KoreIdFacetRegistry(IKsscpEventSink events) => _events = events;

    public async Task RegisterKoreIdAsync(string koreId, string subjectType, string correlationId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(koreId))
            throw new ArgumentException("KoreID required", nameof(koreId));
        _koreIds.TryAdd(koreId, subjectType);
        await Emit(QgmKrptEvents.KoreIdCreated, correlationId,
            ("koreId", koreId), ("subjectType", subjectType));
    }

    public async Task<KoreIdFacet> RegisterFacetAsync(KoreIdFacet facet, string correlationId, CancellationToken ct = default)
    {
        if (facet.IsEffective(DateTimeOffset.UtcNow) == false && facet.Revoked)
            throw new InvalidOperationException($"Facet {facet.FacetId} is already revoked");
        _facets[facet.FacetId] = facet;
        if (_facetIndex.TryGetValue((facet.FacetType, facet.FacetValue), out var existing)
            && !string.Equals(existing, facet.KoreId, StringComparison.Ordinal))
            throw new InvalidOperationException(
                $"Facet {facet.FacetType}:{facet.FacetValue} is already bound to a different KoreID — facets cannot fork identity (§3)");
        _facetIndex[(facet.FacetType, facet.FacetValue)] = facet.KoreId;
        _facetsByKoreId.AddOrUpdate(facet.KoreId,
            _ => new List<string> { facet.FacetId },
            (_, l) => { lock (l) l.Add(facet.FacetId); return l; });
        await Emit(QgmKrptEvents.KoreIdFacetRegistered, correlationId,
            ("koreId", facet.KoreId), ("facetId", facet.FacetId),
            ("facetType", facet.FacetType.ToString()));
        return facet;
    }

    public async Task<bool> RevokeFacetAsync(string facetId, string reason, string correlationId, CancellationToken ct = default)
    {
        if (!_facets.TryGetValue(facetId, out var facet))
            return false;
        var revoked = facet with { Revoked = true };
        _facets[facetId] = revoked;
        _facetIndex.TryRemove((facet.FacetType, facet.FacetValue), out _);
        await Emit(QgmKrptEvents.KoreIdFacetRevoked, correlationId,
            ("koreId", facet.KoreId), ("facetId", facetId), ("reason", reason));
        return true;
    }

    public Task<string?> ResolveKoreIdAsync(KoreIdFacetType facetType, string facetValue, CancellationToken ct = default)
        => Task.FromResult(_facetIndex.TryGetValue((facetType, facetValue), out var id) ? id : null);

    public Task<IReadOnlyList<KoreIdFacet>> FacetsForAsync(string koreId, CancellationToken ct = default)
    {
        var list = new List<KoreIdFacet>();
        if (_facetsByKoreId.TryGetValue(koreId, out var ids))
            lock (ids)
                foreach (var id in ids)
                    if (_facets.TryGetValue(id, out var f))
                        list.Add(f);
        return Task.FromResult<IReadOnlyList<KoreIdFacet>>(list);
    }

    /// <summary>
    /// Spec §29 — deterministic scoped pseudonymous alias: HMAC-SHA256 over
    /// (canonical KoreID + scope) produces a stable, non-reversible alias id.
    /// The raw KoreID is never embedded in the alias.
    /// </summary>
    public Task<KoreIdAlias> CreateScopedAliasAsync(
        string koreId, string scope, TimeSpan? lifetime, string correlationId, CancellationToken ct = default)
    {
        var key = (koreId, scope);
        if (_aliases.TryGetValue(key, out var existing))
            return Task.FromResult(existing);

        var hash = Convert.ToHexString(
            HMACSHA256.HashData(Encoding.UTF8.GetBytes("KOREID-ALIAS-V1"),
                Encoding.UTF8.GetBytes($"{koreId}|{scope}")));
        var alias = new KoreIdAlias
        {
            AliasKoreId = $"KID-ALIAS-{hash[..24]}",
            CanonicalKoreId = koreId,
            Scope = scope,
            CreatedAt = DateTimeOffset.UtcNow,
            ExpiresAt = lifetime is null ? null : DateTimeOffset.UtcNow + lifetime.Value
        };
        _aliases[key] = alias;
        _aliasIndex[alias.AliasKoreId] = alias;
        return Task.FromResult(alias);
    }

    public Task<string?> ResolveAliasAsync(string aliasKoreId, string scope, CancellationToken ct = default)
    {
        if (_aliasIndex.TryGetValue(aliasKoreId, out var alias)
            && string.Equals(alias.Scope, scope, StringComparison.Ordinal)
            && (alias.ExpiresAt is null || alias.ExpiresAt > DateTimeOffset.UtcNow))
            return Task.FromResult<string?>(alias.CanonicalKoreId);
        return Task.FromResult<string?>(null);
    }

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}
