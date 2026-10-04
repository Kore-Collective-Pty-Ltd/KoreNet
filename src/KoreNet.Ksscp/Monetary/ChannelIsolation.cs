using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Monetary;

/// <summary>Spec §27 — the two hard-isolated institutional channels.</summary>
public enum InstitutionalChannel { Ops, Treasury }

/// <summary>
/// Spec §27 — hard isolation between InstitutionalOpsChannel and
/// InstitutionalTreasuryChannel. A treasury-class message on the ops channel is
/// denied outright; both directions require the pairing's communication scope.
/// </summary>
public interface IInstitutionalChannelAuthorizer
{
    Task<bool> AuthorizeAsync(
        string nodeId, string pairingId, InstitutionalChannel channel,
        MessageClass messageClass, CancellationToken ct = default);
}

public sealed class InstitutionalChannelAuthorizer : IInstitutionalChannelAuthorizer
{
    private static readonly HashSet<MessageClass> OpsClasses =
    [
        MessageClass.Ops, MessageClass.Technical, MessageClass.Security,
        MessageClass.Governance, MessageClass.Mandate, MessageClass.Compliance,
        MessageClass.Investigation
    ];

    private static readonly HashSet<MessageClass> TreasuryClasses =
    [
        MessageClass.Treasury, MessageClass.Payment, MessageClass.Settlement,
        MessageClass.Ledger, MessageClass.Reconciliation
    ];

    private readonly KsscpRegistries _registries;

    public InstitutionalChannelAuthorizer(KsscpRegistries registries) => _registries = registries;

    public async Task<bool> AuthorizeAsync(
        string nodeId, string pairingId, InstitutionalChannel channel,
        MessageClass messageClass, CancellationToken ct = default)
    {
        var pairing = await _registries.Trust.GetAsync(pairingId, ct);
        if (pairing is null || !pairing.IsEffective(DateTimeOffset.UtcNow))
            return false;
        if (pairing.BankNodeId != nodeId && pairing.EdgeNodeId != nodeId)
            return false;

        return channel switch
        {
            InstitutionalChannel.Ops =>
                OpsClasses.Contains(messageClass) &&
                pairing.AllowedCommunicationScopes.Contains("ops"),
            InstitutionalChannel.Treasury =>
                TreasuryClasses.Contains(messageClass) &&
                pairing.AllowedCommunicationScopes.Contains("treasury"),
            _ => false
        };
    }
}
