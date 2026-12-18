using Common.Fabric.SettlementTruth;

namespace KorePaymentMirror.Module.Events;

/// <summary>
/// Marker base contract for all payment-mirror lifecycle events fanned out via the
/// Common.Fabric MessageBus (Azure Service Bus topics). Subscribers in the SignalR
/// hub portal, Teams.Integration.Module, KORS / Sentinel agent fleet, and any
/// downstream analytics pipeline bind to topics by subscription rather than via
/// direct project references.
/// </summary>
public abstract record PaymentMirrorEvent(
    string EventType,
    string Uetr,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
{
    /// <summary>
    /// TRUTH-ADOPT: the highest settlement-evidence class this event is entitled
    /// to assert, so downstream consumers cannot collapse distinct evidence
    /// classes into a single "settled" signal. Mirror events never assert
    /// <see cref="SettlementEvidenceClass.BeneficiaryCredit"/> or
    /// <see cref="SettlementEvidenceClass.EndToEndCompletion"/> — those require
    /// authenticated authoritative beneficiary-credit evidence the mirror does
    /// not hold. Aborted/paused lifecycle events carry no evidence class.
    /// </summary>
    public SettlementEvidenceClass? EvidenceClass { get; init; }
}

public sealed record PaymentMirrorMintedEvent(
    string Uetr,
    string CustomerKoreId,
    string Recipient,
    string Asset,
    decimal Amount,
    string Currency,
    string RailName,
    string RailRef,
    string TxHashMint,
    string? ReceiptTokenId,
    bool VaultPaired,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
    : PaymentMirrorEvent("KorePaymentMirror.Minted", Uetr, OccurredAt, CorrelationId);

public sealed record PaymentMirrorMintAbortedEvent(
    string Uetr,
    string Reason,
    string RailName,
    string CustomerKoreId,
    string? OutcomeOrError,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
    : PaymentMirrorEvent("KorePaymentMirror.MintAborted", Uetr, OccurredAt, CorrelationId);

public sealed record PaymentMirrorSettledEvent(
    string Uetr,
    DateTimeOffset SettledAt,
    string TxHashSettle,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
    : PaymentMirrorEvent("KorePaymentMirror.Settled", Uetr, OccurredAt, CorrelationId);

public sealed record PaymentMirrorRedeemedEvent(
    string Uetr,
    decimal Amount,
    decimal NewOutstanding,
    string DestinationBankAccount,
    string? FlashBridgeId,
    string TxHashRedeem,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
    : PaymentMirrorEvent("KorePaymentMirror.Redeemed", Uetr, OccurredAt, CorrelationId);

public sealed record PaymentMirrorProceedsCapturedEvent(
    string Uetr,
    decimal TokenAmount,
    string Venue,
    string VenuePoolAddress,
    string ProceedsAsset,
    decimal UsdcAmount,
    string? BenjiAllocationRef,
    string? StandardCharteredMirrorRef,
    string TxHashProceeds,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
    : PaymentMirrorEvent("KorePaymentMirror.ProceedsCaptured", Uetr, OccurredAt, CorrelationId);

public sealed record PaymentMirrorClosedEvent(
    string Uetr,
    string TxHashClose,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
    : PaymentMirrorEvent("KorePaymentMirror.Closed", Uetr, OccurredAt, CorrelationId);

public sealed record PaymentMirrorPausedEvent(
    string Uetr,
    string Reason,
    string TxHashPause,
    DateTimeOffset OccurredAt,
    string? CorrelationId = null)
    : PaymentMirrorEvent("KorePaymentMirror.Paused", Uetr, OccurredAt, CorrelationId);
