using System.Security.Cryptography;
using System.Text;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Events;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Qgm.Identity;

/// <summary>
/// EF-backed durable implementation of <see cref="IKoreIdFacetRegistry"/> —
/// the production replacement for the in-memory reference implementation
/// <see cref="KoreIdFacetRegistry"/>. Canonical KoreIDs, facets and scoped
/// aliases persist in the fabric database, so identity bindings survive pod
/// restarts and are consistent across replicas.
///
/// Register as singleton — it resolves a scoped <see cref="FabricDbContext"/>
/// per operation via IServiceScopeFactory, so the surrounding Qgm fabric
/// (which consumes this registry from singletons) keeps its lifetimes.
/// The in-memory registry remains available for unit tests and local dev.
/// </summary>
public sealed class EfKoreIdFacetRegistry : IKoreIdFacetRegistry
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IKsscpEventSink _events;

    public EfKoreIdFacetRegistry(IServiceScopeFactory scopeFactory, IKsscpEventSink events)
    {
        _scopeFactory = scopeFactory;
        _events = events;
    }

    public async Task RegisterKoreIdAsync(string koreId, string subjectType, string correlationId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(koreId))
            throw new ArgumentException("KoreID required", nameof(koreId));

        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        // TryAdd semantics — first registration wins
        var exists = await db.QgmKoreIds.AsNoTracking()
            .AnyAsync(k => k.KoreId == koreId, ct);
        if (!exists)
        {
            db.QgmKoreIds.Add(new QgmKoreIdEntity
            {
                KoreId = koreId,
                SubjectType = subjectType,
                RegisteredAtUtc = DateTimeOffset.UtcNow,
            });
            try { await db.SaveChangesAsync(ct); }
            catch (DbUpdateException) { /* racing replica registered first */ }
        }

        await Emit(QgmKrptEvents.KoreIdCreated, correlationId,
            ("koreId", koreId), ("subjectType", subjectType));
    }

    public async Task<KoreIdFacet> RegisterFacetAsync(KoreIdFacet facet, string correlationId, CancellationToken ct = default)
    {
        if (facet.IsEffective(DateTimeOffset.UtcNow) == false && facet.Revoked)
            throw new InvalidOperationException($"Facet {facet.FacetId} is already revoked");

        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        // Spec §3 — a live (type, value) binding may only resolve to one KoreID
        var boundKoreId = await db.QgmKoreIdFacets.AsNoTracking()
            .Where(f => f.FacetType == facet.FacetType.ToString()
                     && f.FacetValue == facet.FacetValue
                     && !f.Revoked)
            .Select(f => f.KoreId)
            .FirstOrDefaultAsync(ct);
        if (boundKoreId is not null && !string.Equals(boundKoreId, facet.KoreId, StringComparison.Ordinal))
            throw new InvalidOperationException(
                $"Facet {facet.FacetType}:{facet.FacetValue} is already bound to a different KoreID — facets cannot fork identity (§3)");

        db.QgmKoreIdFacets.Add(new QgmKoreIdFacetEntity
        {
            FacetId = facet.FacetId,
            KoreId = facet.KoreId,
            FacetType = facet.FacetType.ToString(),
            FacetValue = facet.FacetValue,
            Issuer = facet.Issuer,
            Authority = facet.Authority,
            Jurisdiction = facet.Jurisdiction,
            Purpose = facet.Purpose,
            ValidFromUtc = facet.ValidFrom,
            ValidUntilUtc = facet.ValidUntil,
            Visibility = facet.Visibility.ToString(),
            Classification = facet.Classification,
            AccessPolicy = facet.AccessPolicy,
            DisclosurePolicy = facet.DisclosurePolicy,
            TrustAnchorId = facet.TrustAnchorId,
            Signature = facet.Signature,
            Revoked = facet.Revoked,
        });
        await db.SaveChangesAsync(ct);

        await Emit(QgmKrptEvents.KoreIdFacetRegistered, correlationId,
            ("koreId", facet.KoreId), ("facetId", facet.FacetId),
            ("facetType", facet.FacetType.ToString()));
        return facet;
    }

    public async Task<bool> RevokeFacetAsync(string facetId, string reason, string correlationId, CancellationToken ct = default)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        var row = await db.QgmKoreIdFacets.FirstOrDefaultAsync(f => f.FacetId == facetId, ct);
        if (row is null)
            return false;

        row.Revoked = true;
        row.RevokedAtUtc = DateTimeOffset.UtcNow;
        row.RevokedReason = reason;
        await db.SaveChangesAsync(ct);

        await Emit(QgmKrptEvents.KoreIdFacetRevoked, correlationId,
            ("koreId", row.KoreId), ("facetId", facetId), ("reason", reason));
        return true;
    }

    public async Task<string?> ResolveKoreIdAsync(KoreIdFacetType facetType, string facetValue, CancellationToken ct = default)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        return await db.QgmKoreIdFacets.AsNoTracking()
            .Where(f => f.FacetType == facetType.ToString()
                     && f.FacetValue == facetValue
                     && !f.Revoked)
            .Select(f => f.KoreId)
            .FirstOrDefaultAsync(ct);
    }

    public async Task<IReadOnlyList<KoreIdFacet>> FacetsForAsync(string koreId, CancellationToken ct = default)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        return await db.QgmKoreIdFacets.AsNoTracking()
            .Where(f => f.KoreId == koreId)
            .Select(f => ToDomain(f))
            .ToListAsync(ct);
    }

    /// <summary>
    /// Spec §29 — deterministic scoped pseudonymous alias: HMAC-SHA256 over
    /// (canonical KoreID + scope) produces a stable, non-reversible alias id.
    /// The raw KoreID is never embedded in the alias.
    /// </summary>
    public async Task<KoreIdAlias> CreateScopedAliasAsync(
        string koreId, string scope, TimeSpan? lifetime, string correlationId, CancellationToken ct = default)
    {
        await using var dbScope = _scopeFactory.CreateAsyncScope();
        var db = dbScope.ServiceProvider.GetRequiredService<FabricDbContext>();

        var existing = await db.QgmKoreIdAliases.AsNoTracking()
            .FirstOrDefaultAsync(a => a.CanonicalKoreId == koreId && a.Scope == scope, ct);
        if (existing is not null)
            return ToDomain(existing);

        var hash = Convert.ToHexString(
            HMACSHA256.HashData(Encoding.UTF8.GetBytes("KOREID-ALIAS-V1"),
                Encoding.UTF8.GetBytes($"{koreId}|{scope}")));
        var entity = new QgmKoreIdAliasEntity
        {
            AliasKoreId = $"KID-ALIAS-{hash[..24]}",
            CanonicalKoreId = koreId,
            Scope = scope,
            CreatedAtUtc = DateTimeOffset.UtcNow,
            ExpiresAtUtc = lifetime is null ? null : DateTimeOffset.UtcNow + lifetime.Value,
        };
        db.QgmKoreIdAliases.Add(entity);
        try
        {
            await db.SaveChangesAsync(ct);
        }
        catch (DbUpdateException)
        {
            // Racing replica created the identical deterministic alias — re-read
            var winner = await db.QgmKoreIdAliases.AsNoTracking()
                .FirstAsync(a => a.CanonicalKoreId == koreId && a.Scope == scope, ct);
            return ToDomain(winner);
        }
        return ToDomain(entity);
    }

    public async Task<string?> ResolveAliasAsync(string aliasKoreId, string scope, CancellationToken ct = default)
    {
        await using var dbScope = _scopeFactory.CreateAsyncScope();
        var db = dbScope.ServiceProvider.GetRequiredService<FabricDbContext>();

        var now = DateTimeOffset.UtcNow;
        var alias = await db.QgmKoreIdAliases.AsNoTracking()
            .FirstOrDefaultAsync(a => a.AliasKoreId == aliasKoreId && a.Scope == scope, ct);
        if (alias is not null && (alias.ExpiresAtUtc is null || alias.ExpiresAtUtc > now))
            return alias.CanonicalKoreId;
        return null;
    }

    private static KoreIdFacet ToDomain(QgmKoreIdFacetEntity e) => new()
    {
        FacetId = e.FacetId,
        KoreId = e.KoreId,
        FacetType = Enum.Parse<KoreIdFacetType>(e.FacetType),
        FacetValue = e.FacetValue,
        Issuer = e.Issuer,
        Authority = e.Authority,
        Jurisdiction = e.Jurisdiction,
        Purpose = e.Purpose,
        ValidFrom = e.ValidFromUtc,
        ValidUntil = e.ValidUntilUtc,
        Visibility = Enum.TryParse<FacetVisibility>(e.Visibility, out var v) ? v : FacetVisibility.MandatedObservers,
        Classification = e.Classification,
        AccessPolicy = e.AccessPolicy,
        DisclosurePolicy = e.DisclosurePolicy,
        TrustAnchorId = e.TrustAnchorId,
        Signature = e.Signature,
        Revoked = e.Revoked,
    };

    private static KoreIdAlias ToDomain(QgmKoreIdAliasEntity e) => new()
    {
        AliasKoreId = e.AliasKoreId,
        CanonicalKoreId = e.CanonicalKoreId,
        Scope = e.Scope,
        CreatedAt = e.CreatedAtUtc,
        ExpiresAt = e.ExpiresAtUtc,
    };

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}
