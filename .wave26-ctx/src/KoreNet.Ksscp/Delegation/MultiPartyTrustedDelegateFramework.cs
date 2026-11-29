using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Delegation;

/// <summary>
/// Spec §5 — KoreNation may be trusted by many parties simultaneously, but every
/// delegation is independent. The framework NEVER infers: "party A delegated X,
/// therefore party B delegated X."
/// </summary>
public interface IMultiPartyTrustedDelegateFramework
{
    Task<DelegationRecord> IssueDelegationAsync(DelegationRecord delegation, string correlationId, CancellationToken ct = default);
    Task<DelegationRecord> RevokeDelegationAsync(string delegationId, string revokedBy, string reason, string correlationId, CancellationToken ct = default);

    /// <summary>
    /// True only if THIS delegator delegated THIS operation in THIS scope to THIS
    /// delegate, the delegation is effective, and its parent mandate is effective.
    /// Delegator identity is always checked — never inferred across parties.
    /// </summary>
    Task<bool> IsDelegatedAsync(
        string delegatorId,
        string delegateId,
        string operation,
        string scope,
        DateTimeOffset now,
        CancellationToken ct = default);
}

public sealed class MultiPartyTrustedDelegateFramework : IMultiPartyTrustedDelegateFramework
{
    private readonly KsscpRegistries _registries;
    private readonly IKsscpEventSink _events;

    public MultiPartyTrustedDelegateFramework(KsscpRegistries registries, IKsscpEventSink events)
    {
        _registries = registries;
        _events = events;
    }

    public async Task<DelegationRecord> IssueDelegationAsync(
        DelegationRecord delegation, string correlationId, CancellationToken ct = default)
    {
        var mandate = await _registries.Mandate.GetAsync(delegation.MandateId, ct)
            ?? throw new InvalidOperationException(
                $"Delegation {delegation.DelegationId} references mandate {delegation.MandateId} which does not exist — delegations require an explicit mandate");

        if (!mandate.IsEffective(DateTimeOffset.UtcNow))
            throw new InvalidOperationException($"Mandate {mandate.MandateId} is revoked or expired");

        if (!string.Equals(mandate.GrantedBy, delegation.DelegatorId, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException(
                $"Mandate {mandate.MandateId} was granted by {mandate.GrantedBy}, not {delegation.DelegatorId} — authority cannot be assumed");

        foreach (var scope in delegation.Scopes)
        {
            if (!mandate.CoversScope(scope))
                throw new InvalidOperationException(
                    $"Delegation scope '{scope}' exceeds mandate {mandate.MandateId} scopes");
        }

        await _registries.Delegation.PutAsync(delegation.DelegationId, delegation, correlationId, ct);
        return delegation;
    }

    public async Task<DelegationRecord> RevokeDelegationAsync(
        string delegationId, string revokedBy, string reason, string correlationId, CancellationToken ct = default)
    {
        var delegation = await _registries.Delegation.GetAsync(delegationId, ct)
            ?? throw new KeyNotFoundException($"Delegation {delegationId} not found");

        var revoked = delegation with { Revoked = true };
        await _registries.Delegation.ReplaceAsync(delegationId, delegation, revoked, correlationId, ct);

        await _registries.Revocation.PutAsync(
            $"REV-{delegationId}-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}",
            new RevocationRecord
            {
                RevocationId = $"REV-{delegationId}-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}",
                TargetKind = "delegation",
                TargetId = delegationId,
                RevokedAt = DateTimeOffset.UtcNow,
                Reason = reason,
                RevokedBy = revokedBy
            }, correlationId, ct);

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.GovernanceDelegationRevoked,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["delegationId"] = delegationId,
                ["revokedBy"] = revokedBy
            }
        }, ct);

        return revoked;
    }

    public async Task<bool> IsDelegatedAsync(
        string delegatorId, string delegateId, string operation, string scope,
        DateTimeOffset now, CancellationToken ct = default)
    {
        var delegations = await _registries.Delegation.ListAsync(ct);

        foreach (var d in delegations)
        {
            // Per-party isolation: delegator and delegate must match exactly.
            if (!string.Equals(d.DelegatorId, delegatorId, StringComparison.OrdinalIgnoreCase) ||
                !string.Equals(d.DelegateId, delegateId, StringComparison.OrdinalIgnoreCase))
                continue;
            if (!d.IsEffective(now) || !d.Permits(operation, scope))
                continue;

            var mandate = await _registries.Mandate.GetAsync(d.MandateId, ct);
            if (mandate is { } m && m.IsEffective(now))
                return true;
        }

        return false;
    }
}
