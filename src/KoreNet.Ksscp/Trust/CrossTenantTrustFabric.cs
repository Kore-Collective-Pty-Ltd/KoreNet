using System.Collections.Concurrent;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Trust;

/// <summary>
/// Spec §29/§30 — the federated cross-tenant trust fabric. Trust is explicit,
/// scoped, revocable and auditable; every tenant retains a local veto. Shared
/// trust never implies shared sovereignty.
/// </summary>
public interface ICrossTenantTrustFabric
{
    Task<TenantTrustRelationship> GrantTrustAsync(TenantTrustRelationship relationship, string correlationId, CancellationToken ct = default);
    Task<TenantTrustRelationship> RevokeTrustAsync(string relationshipId, string revokedBy, string correlationId, CancellationToken ct = default);

    /// <summary>Either tenant may veto — the relationship is suspended immediately.</summary>
    Task<TenantTrustRelationship> ExerciseLocalVetoAsync(string relationshipId, string vetoingTenantId, string correlationId, CancellationToken ct = default);

    /// <summary>True only if an effective relationship covers this exact scope.</summary>
    Task<bool> IsTrustedAsync(string grantorTenantId, string granteeTenantId, string scope, CancellationToken ct = default);
}

public sealed class CrossTenantTrustFabric : ICrossTenantTrustFabric
{
    private readonly KsscpRegistries _registries;
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<string, TenantTrustRelationship> _relationships = new();

    public CrossTenantTrustFabric(KsscpRegistries registries, IKsscpEventSink events)
    {
        _registries = registries;
        _events = events;
    }

    public async Task<TenantTrustRelationship> GrantTrustAsync(
        TenantTrustRelationship relationship, string correlationId, CancellationToken ct = default)
    {
        // Fail closed: the delegation backing this trust must exist and be effective.
        var delegation = await _registries.Delegation.GetAsync(relationship.DelegationId, ct)
            ?? throw new InvalidOperationException(
                $"Cross-tenant trust {relationship.RelationshipId} has no delegation — trust is never assumed");
        if (!delegation.IsEffective(DateTimeOffset.UtcNow))
            throw new InvalidOperationException($"Delegation {delegation.DelegationId} is revoked or expired");

        var mandate = await _registries.Mandate.GetAsync(delegation.MandateId, ct);
        if (mandate is null || !mandate.IsEffective(DateTimeOffset.UtcNow))
            throw new InvalidOperationException("Underlying mandate is absent, revoked or expired");

        // Trust scopes may never exceed what the delegation actually delegates.
        var uncovered = relationship.Scopes.Where(s => !delegation.Scopes.Contains(s)).ToArray();
        if (uncovered.Length > 0)
            throw new InvalidOperationException(
                $"Trust relationship requests scopes beyond delegation: {string.Join(", ", uncovered)}");

        _relationships[relationship.RelationshipId] = relationship;
        await EmitAsync(KrptEvents.TrustTenantPaired, correlationId, ct,
            ("relationshipId", relationship.RelationshipId),
            ("grantor", relationship.GrantorTenantId),
            ("grantee", relationship.GranteeTenantId));
        return relationship;
    }

    public async Task<TenantTrustRelationship> RevokeTrustAsync(
        string relationshipId, string revokedBy, string correlationId, CancellationToken ct = default)
    {
        if (!_relationships.TryGetValue(relationshipId, out var rel))
            throw new KeyNotFoundException($"Trust relationship {relationshipId} not found");
        var revoked = rel with { Revoked = true };
        _relationships[relationshipId] = revoked;
        await EmitAsync(KrptEvents.TrustWhitelistChanged, correlationId, ct,
            ("relationshipId", relationshipId), ("revokedBy", revokedBy));
        return revoked;
    }

    public async Task<TenantTrustRelationship> ExerciseLocalVetoAsync(
        string relationshipId, string vetoingTenantId, string correlationId, CancellationToken ct = default)
    {
        if (!_relationships.TryGetValue(relationshipId, out var rel))
            throw new KeyNotFoundException($"Trust relationship {relationshipId} not found");
        if (vetoingTenantId != rel.GrantorTenantId && vetoingTenantId != rel.GranteeTenantId)
            throw new InvalidOperationException(
                $"Only the relationship's tenants hold a local veto; {vetoingTenantId} is not a party");

        var vetoed = rel with { VetoedBy = rel.VetoedBy.Append(vetoingTenantId).ToHashSet() };
        _relationships[relationshipId] = vetoed;
        await EmitAsync(KrptEvents.TrustWhitelistChanged, correlationId, ct,
            ("relationshipId", relationshipId), ("vetoedBy", vetoingTenantId));
        return vetoed;
    }

    public Task<bool> IsTrustedAsync(
        string grantorTenantId, string granteeTenantId, string scope, CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var trusted = _relationships.Values.Any(r =>
            r.IsEffective(now) &&
            string.Equals(r.GrantorTenantId, grantorTenantId, StringComparison.OrdinalIgnoreCase) &&
            string.Equals(r.GranteeTenantId, granteeTenantId, StringComparison.OrdinalIgnoreCase) &&
            r.Grants(scope));
        return Task.FromResult(trusted);
    }

    private Task EmitAsync(string eventType, string correlationId, CancellationToken ct, params (string, string)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = eventType,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Item1, a => a.Item2)
        }, ct).AsTask();
}
