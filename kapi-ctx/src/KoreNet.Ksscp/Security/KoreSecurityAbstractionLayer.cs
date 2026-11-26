using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Security;

/// <summary>
/// Spec §28 — the security abstraction layer. Every capability check resolves the
/// node's pairing, its delegation and its certificate. Absence of scope means denied.
/// </summary>
public interface IKoreSecurityAbstractionLayer
{
    Task<bool> IsTrustedAsync(string nodeId, CancellationToken ct = default);
    Task<bool> CanSendAsync(string nodeId, string pairingId, CancellationToken ct = default);
    Task<bool> CanReceiveAsync(string nodeId, string pairingId, CancellationToken ct = default);
    Task<bool> CanRequestPaymentAsync(string nodeId, string pairingId, CancellationToken ct = default);
    Task<bool> CanRequestSettlementAsync(string nodeId, string pairingId, CancellationToken ct = default);
    Task<bool> CanObserveLedgerAsync(string nodeId, string pairingId, string ledgerScope, CancellationToken ct = default);
    Task<bool> CanAccessNostroAsync(string nodeId, string pairingId, CancellationToken ct = default);
    Task<bool> CanReconcileAsync(string nodeId, string pairingId, CancellationToken ct = default);
    Task<bool> CanCommunicateWithOpsAsync(string nodeId, string pairingId, CancellationToken ct = default);
    Task<bool> CanCommunicateWithTreasuryAsync(string nodeId, string pairingId, CancellationToken ct = default);
}

public sealed class KoreSecurityAbstractionLayer : IKoreSecurityAbstractionLayer
{
    private readonly KsscpRegistries _registries;
    private readonly IKsscpEventSink _events;

    public KoreSecurityAbstractionLayer(KsscpRegistries registries, IKsscpEventSink events)
    {
        _registries = registries;
        _events = events;
    }

    public async Task<bool> IsTrustedAsync(string nodeId, CancellationToken ct = default)
    {
        var node = await _registries.Node.GetAsync(nodeId, ct);
        return node is { Revoked: false };
    }

    /// <summary>
    /// Core check: node exists, unrevoked, pairing effective, operation in the
    /// pairing's allowed set and covered by the backing delegation.
    /// </summary>
    private async Task<bool> AllowedAsync(
        string nodeId, string pairingId,
        Func<NodePairingIdentity, IReadOnlySet<string>> scopeSelector,
        string requiredScope, string operation,
        CancellationToken ct)
    {
        var node = await _registries.Node.GetAsync(nodeId, ct);
        if (node is not { Revoked: false })
            return false;

        var pairing = await _registries.Trust.GetAsync(pairingId, ct);
        if (pairing is null || !pairing.IsEffective(DateTimeOffset.UtcNow))
            return false;
        if (pairing.BankNodeId != nodeId && pairing.EdgeNodeId != nodeId)
            return false;
        if (!scopeSelector(pairing).Contains(requiredScope))
            return false;

        var delegation = await _registries.Delegation.GetAsync(pairing.DelegationId, ct);
        if (delegation is null || !delegation.IsEffective(DateTimeOffset.UtcNow))
            return false;
        if (!delegation.Operations.Contains(operation))
            return false;

        return true;
    }

    public Task<bool> CanSendAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedCommunicationScopes, "send", "send", ct);

    public Task<bool> CanReceiveAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedCommunicationScopes, "receive", "receive", ct);

    public Task<bool> CanRequestPaymentAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedOperations, "payment_request", "payment_request", ct);

    public Task<bool> CanRequestSettlementAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedSettlementScopes, "settlement_request", "settlement_request", ct);

    public Task<bool> CanObserveLedgerAsync(string nodeId, string pairingId, string ledgerScope, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedLedgerScopes, ledgerScope, "ledger_observation", ct);

    public Task<bool> CanAccessNostroAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedLedgerScopes, "nostro", "nostro_access", ct);

    public Task<bool> CanReconcileAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedLedgerScopes, "reconciliation", "reconcile", ct);

    public Task<bool> CanCommunicateWithOpsAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedCommunicationScopes, "ops", "ops_comms", ct);

    public Task<bool> CanCommunicateWithTreasuryAsync(string nodeId, string pairingId, CancellationToken ct)
        => AllowedAsync(nodeId, pairingId, p => p.AllowedCommunicationScopes, "treasury", "treasury_comms", ct);
}
