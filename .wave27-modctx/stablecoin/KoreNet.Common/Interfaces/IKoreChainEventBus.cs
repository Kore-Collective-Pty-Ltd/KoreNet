namespace KoreNet.Common.Interfaces;

/// <summary>
/// KoreChain / ESC (Escrow Smart Contract) event bus interface.
/// All settlement, payment, and escrow events MUST be published to the chain.
/// This is the sovereign immutable audit trail for all Layer 4 operations.
/// </summary>
public interface IKoreChainEventBus
{
    /// <summary>Publishes a generic KoreChain event.</summary>
    Task PublishAsync(KoreChainEvent evt, CancellationToken cancellationToken = default);

    /// <summary>Publishes an escrow lifecycle event (ESC protocol).</summary>
    Task PublishEscrowEventAsync(EscrowChainEvent evt, CancellationToken cancellationToken = default);

    /// <summary>Publishes a settlement state transition event.</summary>
    Task PublishSettlementEventAsync(SettlementChainEvent evt, CancellationToken cancellationToken = default);

    /// <summary>Publishes a payment execution event.</summary>
    Task PublishPaymentEventAsync(PaymentChainEvent evt, CancellationToken cancellationToken = default);

    /// <summary>Publishes a vault state change event.</summary>
    Task PublishVaultEventAsync(VaultChainEvent evt, CancellationToken cancellationToken = default);

    /// <summary>Publishes a compliance/audit event.</summary>
    Task PublishComplianceEventAsync(ComplianceChainEvent evt, CancellationToken cancellationToken = default);
}

/// <summary>Base KoreChain event — all chain events derive from this.</summary>
public abstract class KoreChainEvent
{
    public string EventId { get; init; } = Guid.NewGuid().ToString("N");
    public string EventType { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public string ServiceName { get; init; } = string.Empty;
    public string? KoreId { get; init; }
    public string? Uetr { get; init; }
    public string? Corridor { get; init; }
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
    public string SchemaVersion { get; init; } = "1.0";
    public Dictionary<string, object?> Payload { get; init; } = new();
}

/// <summary>ESC (Escrow Smart Contract) lifecycle event.</summary>
public sealed class EscrowChainEvent : KoreChainEvent
{
    public string EscrowId { get; init; } = string.Empty;
    public string EscrowState { get; init; } = string.Empty; // Created, Funded, Released, Reverted
    public decimal Amount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public string? BeneficiaryKoreId { get; init; }
    public string? PayorKoreId { get; init; }
    public DateTime? ExpiresAt { get; init; }
}

/// <summary>Settlement state transition on the KoreChain.</summary>
public sealed class SettlementChainEvent : KoreChainEvent
{
    public string SettlementId { get; init; } = string.Empty;
    public string PreviousState { get; init; } = string.Empty;
    public string NewState { get; init; } = string.Empty;
    public decimal SettledAmount { get; init; }
    public string SettlementCurrency { get; init; } = string.Empty;
    public string? RailId { get; init; }
    public string? Netting { get; init; }
}

/// <summary>Payment execution event on the KoreChain.</summary>
public sealed class PaymentChainEvent : KoreChainEvent
{
    public string PaymentId { get; init; } = string.Empty;
    public string PaymentState { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public string? SenderBic { get; init; }
    public string? ReceiverBic { get; init; }
    public string? PaymentRail { get; init; }
    public string? SwiftMsgType { get; init; }
}

/// <summary>Vault state change event on the KoreChain.</summary>
public sealed class VaultChainEvent : KoreChainEvent
{
    public string VaultId { get; init; } = string.Empty;
    public string Operation { get; init; } = string.Empty;
    public decimal BalanceDelta { get; init; }
    public string Currency { get; init; } = string.Empty;
    public decimal NewBalance { get; init; }
    public string? VaultOwnerKoreId { get; init; }
}

/// <summary>Compliance/regulatory event on the KoreChain.</summary>
public sealed class ComplianceChainEvent : KoreChainEvent
{
    public string ComplianceRule { get; init; } = string.Empty;
    public string Decision { get; init; } = string.Empty; // Approved, Rejected, Flagged, Escalated
    public string? RegulatoryBody { get; init; }
    public string? Jurisdiction { get; init; }
    public string? EvidenceRef { get; init; }
}
