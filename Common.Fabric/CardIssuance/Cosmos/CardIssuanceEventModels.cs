using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;
using System.Security.Cryptography;

namespace Common.Fabric.CardIssuance.Cosmos
{
    /// <summary>
    /// Base class for all card issuance events stored in Cosmos DB.
    /// Events are immutable and form the event stream for event sourcing.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    public abstract class CardIssuanceEventBase
    {
        [JsonPropertyName("id")]
        public string Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [JsonPropertyName("partitionKey")]
        public string PartitionKey { get; set; } = string.Empty;

        [JsonPropertyName("eventType")]
        public abstract string EventType { get; }

        [JsonPropertyName("aggregateType")]
        public abstract string AggregateType { get; }

        [JsonPropertyName("aggregateId")]
        public string AggregateId { get; set; } = string.Empty;

        [JsonPropertyName("version")]
        public long Version { get; set; }

        [JsonPropertyName("correlationId")]
        public string? CorrelationId { get; set; }

        [JsonPropertyName("causationId")]
        public string? CausationId { get; set; }

        [JsonPropertyName("timestamp")]
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        [JsonPropertyName("actorId")]
        public string? ActorId { get; set; }

        [JsonPropertyName("actorType")]
        public string? ActorType { get; set; }

        [JsonPropertyName("lickSignatureHash")]
        public string? LickSignatureHash { get; set; }

        [JsonPropertyName("lickVariant")]
        public string? LickVariant { get; set; }

        [JsonPropertyName("programCode")]
        public string ProgramCode { get; set; } = "KOREONE_GLOBAL_BLACK_WE";

        [JsonPropertyName("metadata")]
        public Dictionary<string, object>? Metadata { get; set; }
    }

    // ============================================================================
    // Card Stock Events
    // ============================================================================

    public class CardStockBatchReceivedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockBatchReceived";
        public override string AggregateType => "CardStockBatch";

        [JsonPropertyName("batchId")]
        public long BatchId { get; set; }

        [JsonPropertyName("supplier")]
        public string Supplier { get; set; } = string.Empty;

        [JsonPropertyName("batchRef")]
        public string BatchRef { get; set; } = string.Empty;

        [JsonPropertyName("quantity")]
        public int Quantity { get; set; }

        [JsonPropertyName("binRange")]
        public string? BinRange { get; set; }

        [JsonPropertyName("scheme")]
        public string Scheme { get; set; } = "MASTERCARD";

        [JsonPropertyName("productTier")]
        public string ProductTier { get; set; } = "WORLD_ELITE";
    }

    public class CardStockBatchQcPassedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockBatchQcPassed";
        public override string AggregateType => "CardStockBatch";

        [JsonPropertyName("batchId")]
        public long BatchId { get; set; }

        [JsonPropertyName("qcNotes")]
        public string? QcNotes { get; set; }

        [JsonPropertyName("qcPassedBy")]
        public string? QcPassedBy { get; set; }
    }

    public class CardStockBatchLockedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockBatchLocked";
        public override string AggregateType => "CardStockBatch";

        [JsonPropertyName("batchId")]
        public long BatchId { get; set; }

        [JsonPropertyName("reason")]
        public string? Reason { get; set; }
    }

    public class CardStockBatchDepletedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockBatchDepleted";
        public override string AggregateType => "CardStockBatch";

        [JsonPropertyName("batchId")]
        public long BatchId { get; set; }

        [JsonPropertyName("totalIssued")]
        public int TotalIssued { get; set; }

        [JsonPropertyName("totalDestroyed")]
        public int TotalDestroyed { get; set; }
    }

    public class CardStockItemReservedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockItemReserved";
        public override string AggregateType => "CardStockItem";

        [JsonPropertyName("itemId")]
        public long ItemId { get; set; }

        [JsonPropertyName("batchId")]
        public long BatchId { get; set; }

        [JsonPropertyName("reservedForTenantId")]
        public string ReservedForTenantId { get; set; } = string.Empty;

        [JsonPropertyName("physicalSerialRef")]
        public string? PhysicalSerialRef { get; set; }
    }

    public class CardStockItemPersonalizedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockItemPersonalized";
        public override string AggregateType => "CardStockItem";

        [JsonPropertyName("itemId")]
        public long ItemId { get; set; }

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("personalizationJobRef")]
        public string? PersonalizationJobRef { get; set; }
    }

    public class CardStockItemShippedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockItemShipped";
        public override string AggregateType => "CardStockItem";

        [JsonPropertyName("itemId")]
        public long ItemId { get; set; }

        [JsonPropertyName("shippingTrackingRef")]
        public string? ShippingTrackingRef { get; set; }

        [JsonPropertyName("shippingCarrier")]
        public string? ShippingCarrier { get; set; }
    }

    public class CardStockItemDestroyedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardStockItemDestroyed";
        public override string AggregateType => "CardStockItem";

        [JsonPropertyName("itemId")]
        public long ItemId { get; set; }

        [JsonPropertyName("destructionReason")]
        public string DestructionReason { get; set; } = string.Empty;

        [JsonPropertyName("destructionCertificateRef")]
        public string? DestructionCertificateRef { get; set; }
    }

    // ============================================================================
    // Card Issuance Events
    // ============================================================================

    public class CardRequestedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardRequested";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("externalCardId")]
        public Guid ExternalCardId { get; set; }

        [JsonPropertyName("cardType")]
        public string CardType { get; set; } = string.Empty;

        [JsonPropertyName("cardholderKoreId")]
        public string? CardholderKoreId { get; set; }

        [JsonPropertyName("cardStockItemId")]
        public long? CardStockItemId { get; set; }
    }

    public class CardIssuedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardIssued";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("externalCardId")]
        public Guid ExternalCardId { get; set; }

        [JsonPropertyName("maskedPan")]
        public string MaskedPan { get; set; } = string.Empty;

        [JsonPropertyName("expiryMmyy")]
        public string ExpiryMmyy { get; set; } = string.Empty;

        [JsonPropertyName("processorCardRef")]
        public string? ProcessorCardRef { get; set; }

        [JsonPropertyName("scheme")]
        public string Scheme { get; set; } = "MASTERCARD";

        [JsonPropertyName("productTier")]
        public string ProductTier { get; set; } = "WORLD_ELITE";
    }

    public class CardActivatedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardActivated";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("externalCardId")]
        public Guid ExternalCardId { get; set; }

        [JsonPropertyName("activatedAt")]
        public DateTime ActivatedAt { get; set; }

        [JsonPropertyName("dampeningWindowEndsAt")]
        public DateTime DampeningWindowEndsAt { get; set; }
    }

    public class CardSuspendedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardSuspended";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("externalCardId")]
        public Guid ExternalCardId { get; set; }

        [JsonPropertyName("reason")]
        public string Reason { get; set; } = string.Empty;

        [JsonPropertyName("suspendedAt")]
        public DateTime SuspendedAt { get; set; }
    }

    public class CardUnsuspendedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardUnsuspended";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("externalCardId")]
        public Guid ExternalCardId { get; set; }

        [JsonPropertyName("reason")]
        public string? Reason { get; set; }

        [JsonPropertyName("approvedBy")]
        public string? ApprovedBy { get; set; }
    }

    public class CardClosedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardClosed";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("externalCardId")]
        public Guid ExternalCardId { get; set; }

        [JsonPropertyName("closureReason")]
        public string ClosureReason { get; set; } = string.Empty;

        [JsonPropertyName("closureRequestedBy")]
        public string? ClosureRequestedBy { get; set; }

        [JsonPropertyName("closedAt")]
        public DateTime ClosedAt { get; set; }
    }

    public class CardReplacedEvent : CardIssuanceEventBase
    {
        public override string EventType => "CardReplaced";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("oldIssuedCardId")]
        public long OldIssuedCardId { get; set; }

        [JsonPropertyName("newIssuedCardId")]
        public long NewIssuedCardId { get; set; }

        [JsonPropertyName("newExternalCardId")]
        public Guid NewExternalCardId { get; set; }

        [JsonPropertyName("replacementReason")]
        public string ReplacementReason { get; set; } = string.Empty;
    }

    // ============================================================================
    // PIN Events
    // ============================================================================

    public class PinSetInitiatedEvent : CardIssuanceEventBase
    {
        public override string EventType => "PinSetInitiated";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("pinSetSessionId")]
        public string PinSetSessionId { get; set; } = string.Empty;

        [JsonPropertyName("expiresAt")]
        public DateTime ExpiresAt { get; set; }
    }

    public class PinSetCompletedEvent : CardIssuanceEventBase
    {
        public override string EventType => "PinSetCompleted";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("pinSetSessionId")]
        public string PinSetSessionId { get; set; } = string.Empty;
    }

    public class PinChangeInitiatedEvent : CardIssuanceEventBase
    {
        public override string EventType => "PinChangeInitiated";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("pinChangeSessionId")]
        public string PinChangeSessionId { get; set; } = string.Empty;

        [JsonPropertyName("expiresAt")]
        public DateTime ExpiresAt { get; set; }
    }

    public class PinChangeCompletedEvent : CardIssuanceEventBase
    {
        public override string EventType => "PinChangeCompleted";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("pinChangeSessionId")]
        public string PinChangeSessionId { get; set; } = string.Empty;
    }

    // ============================================================================
    // Virtual Card Mirror Events
    // ============================================================================

    public class VirtualCardCreatedEvent : CardIssuanceEventBase
    {
        public override string EventType => "VirtualCardCreated";
        public override string AggregateType => "VirtualCardMirror";

        [JsonPropertyName("virtualMirrorId")]
        public long VirtualMirrorId { get; set; }

        [JsonPropertyName("mirrorGroupId")]
        public Guid MirrorGroupId { get; set; }

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("walletProvider")]
        public string? WalletProvider { get; set; }

        [JsonPropertyName("deviceType")]
        public string? DeviceType { get; set; }
    }

    public class VirtualCardProvisionedEvent : CardIssuanceEventBase
    {
        public override string EventType => "VirtualCardProvisioned";
        public override string AggregateType => "VirtualCardMirror";

        [JsonPropertyName("virtualMirrorId")]
        public long VirtualMirrorId { get; set; }

        [JsonPropertyName("tokenReferenceId")]
        public string? TokenReferenceId { get; set; }

        [JsonPropertyName("lastFourDpan")]
        public string? LastFourDpan { get; set; }

        [JsonPropertyName("provisionedAt")]
        public DateTime ProvisionedAt { get; set; }
    }

    public class VirtualCardSuspendedEvent : CardIssuanceEventBase
    {
        public override string EventType => "VirtualCardSuspended";
        public override string AggregateType => "VirtualCardMirror";

        [JsonPropertyName("virtualMirrorId")]
        public long VirtualMirrorId { get; set; }

        [JsonPropertyName("reason")]
        public string Reason { get; set; } = string.Empty;

        [JsonPropertyName("suspendedAt")]
        public DateTime SuspendedAt { get; set; }
    }

    public class VirtualCardDeactivatedEvent : CardIssuanceEventBase
    {
        public override string EventType => "VirtualCardDeactivated";
        public override string AggregateType => "VirtualCardMirror";

        [JsonPropertyName("virtualMirrorId")]
        public long VirtualMirrorId { get; set; }

        [JsonPropertyName("reason")]
        public string Reason { get; set; } = string.Empty;

        [JsonPropertyName("deactivatedAt")]
        public DateTime DeactivatedAt { get; set; }
    }

    public class MirrorGroupMergedEvent : CardIssuanceEventBase
    {
        public override string EventType => "MirrorGroupMerged";
        public override string AggregateType => "VirtualCardMirror";

        [JsonPropertyName("mirrorGroupId")]
        public Guid MirrorGroupId { get; set; }

        [JsonPropertyName("physicalCardId")]
        public long PhysicalCardId { get; set; }

        [JsonPropertyName("virtualCardId")]
        public long VirtualCardId { get; set; }

        [JsonPropertyName("newMirrorState")]
        public string NewMirrorState { get; set; } = "BOTH";
    }

    // ============================================================================
    // Vault Binding Events
    // ============================================================================

    public class VaultBindingProposedEvent : CardIssuanceEventBase
    {
        public override string EventType => "VaultBindingProposed";
        public override string AggregateType => "VaultInstrumentBinding";

        [JsonPropertyName("bindingId")]
        public long BindingId { get; set; }

        [JsonPropertyName("vaultId")]
        public string VaultId { get; set; } = string.Empty;

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("koreId")]
        public string KoreId { get; set; } = string.Empty;

        [JsonPropertyName("liquidityDirection")]
        public string LiquidityDirection { get; set; } = "VAULT_ONLY";
    }

    public class VaultBindingPendingEvent : CardIssuanceEventBase
    {
        public override string EventType => "VaultBindingPending";
        public override string AggregateType => "VaultInstrumentBinding";

        [JsonPropertyName("bindingId")]
        public long BindingId { get; set; }

        [JsonPropertyName("pendingReason")]
        public string? PendingReason { get; set; }
    }

    public class VaultBindingActivatedEvent : CardIssuanceEventBase
    {
        public override string EventType => "VaultBindingActivated";
        public override string AggregateType => "VaultInstrumentBinding";

        [JsonPropertyName("bindingId")]
        public long BindingId { get; set; }

        [JsonPropertyName("activatedAt")]
        public DateTime ActivatedAt { get; set; }

        [JsonPropertyName("dampeningWindowEndsAt")]
        public DateTime DampeningWindowEndsAt { get; set; }

        [JsonPropertyName("spendingState")]
        public string SpendingState { get; set; } = "HARD_BLOCK";
    }

    public class VaultBindingFrozenEvent : CardIssuanceEventBase
    {
        public override string EventType => "VaultBindingFrozen";
        public override string AggregateType => "VaultInstrumentBinding";

        [JsonPropertyName("bindingId")]
        public long BindingId { get; set; }

        [JsonPropertyName("freezeReason")]
        public string FreezeReason { get; set; } = string.Empty;

        [JsonPropertyName("freezeInitiatedBy")]
        public string? FreezeInitiatedBy { get; set; }

        [JsonPropertyName("sentinelAlertId")]
        public string? SentinelAlertId { get; set; }

        [JsonPropertyName("frozenAt")]
        public DateTime FrozenAt { get; set; }
    }

    public class VaultBindingUnfrozenEvent : CardIssuanceEventBase
    {
        public override string EventType => "VaultBindingUnfrozen";
        public override string AggregateType => "VaultInstrumentBinding";

        [JsonPropertyName("bindingId")]
        public long BindingId { get; set; }

        [JsonPropertyName("unfreezeReason")]
        public string? UnfreezeReason { get; set; }

        [JsonPropertyName("approvedBy")]
        public string? ApprovedBy { get; set; }
    }

    public class VaultBindingUnboundEvent : CardIssuanceEventBase
    {
        public override string EventType => "VaultBindingUnbound";
        public override string AggregateType => "VaultInstrumentBinding";

        [JsonPropertyName("bindingId")]
        public long BindingId { get; set; }

        [JsonPropertyName("unbindReason")]
        public string UnbindReason { get; set; } = string.Empty;

        [JsonPropertyName("unboundAt")]
        public DateTime UnboundAt { get; set; }
    }

    // ============================================================================
    // Sentinel Events
    // ============================================================================

    public class SentinelKillSwitchTriggeredEvent : CardIssuanceEventBase
    {
        public override string EventType => "SentinelKillSwitchTriggered";
        public override string AggregateType => "Sentinel";

        [JsonPropertyName("killSwitchId")]
        public string KillSwitchId { get; set; } = string.Empty;

        [JsonPropertyName("scope")]
        public string Scope { get; set; } = string.Empty;

        [JsonPropertyName("scopeId")]
        public string ScopeId { get; set; } = string.Empty;

        [JsonPropertyName("reason")]
        public string Reason { get; set; } = string.Empty;

        [JsonPropertyName("cardsFrozen")]
        public int CardsFrozen { get; set; }

        [JsonPropertyName("bindingsFrozen")]
        public int BindingsFrozen { get; set; }

        [JsonPropertyName("triggeredAt")]
        public DateTime TriggeredAt { get; set; }
    }

    public class FraudAlertTriggeredEvent : CardIssuanceEventBase
    {
        public override string EventType => "FraudAlertTriggered";
        public override string AggregateType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("alertId")]
        public string AlertId { get; set; } = string.Empty;

        [JsonPropertyName("alertType")]
        public string AlertType { get; set; } = string.Empty;

        [JsonPropertyName("riskScore")]
        public int RiskScore { get; set; }

        [JsonPropertyName("riskFactors")]
        public List<string>? RiskFactors { get; set; }
    }
}
