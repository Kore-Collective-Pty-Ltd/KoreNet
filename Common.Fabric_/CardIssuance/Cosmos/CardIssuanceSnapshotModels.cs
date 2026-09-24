using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.CardIssuance.Cosmos
{
    /// <summary>
    /// Base class for all card issuance state snapshots stored in Cosmos DB.
    /// Snapshots represent the current state of an aggregate after applying all events.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    public abstract class CardIssuanceSnapshotBase
    {
        [JsonPropertyName("id")]
        public string Id { get; set; } = string.Empty;

        [JsonPropertyName("partitionKey")]
        public string PartitionKey { get; set; } = string.Empty;

        [JsonPropertyName("snapshotType")]
        public abstract string SnapshotType { get; }

        [JsonPropertyName("aggregateId")]
        public string AggregateId { get; set; } = string.Empty;

        [JsonPropertyName("version")]
        public long Version { get; set; }

        [JsonPropertyName("lastEventId")]
        public string? LastEventId { get; set; }

        [JsonPropertyName("lastEventTimestamp")]
        public DateTime? LastEventTimestamp { get; set; }

        [JsonPropertyName("programCode")]
        public string ProgramCode { get; set; } = "KOREONE_GLOBAL_BLACK_WE";

        [JsonPropertyName("createdAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [JsonPropertyName("updatedAt")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [JsonPropertyName("ttl")]
        public int? Ttl { get; set; }
    }

    // ============================================================================
    // Card Stock State Machine Snapshots
    // State: BLANK -> RESERVED -> PERSONALIZED -> SHIPPED (or DESTROYED)
    // ============================================================================

    public class CardStockBatchSnapshot : CardIssuanceSnapshotBase
    {
        public override string SnapshotType => "CardStockBatch";

        [JsonPropertyName("batchId")]
        public long BatchId { get; set; }

        [JsonPropertyName("scheme")]
        public string Scheme { get; set; } = "MASTERCARD";

        [JsonPropertyName("productTier")]
        public string ProductTier { get; set; } = "WORLD_ELITE";

        [JsonPropertyName("supplier")]
        public string Supplier { get; set; } = string.Empty;

        [JsonPropertyName("batchRef")]
        public string BatchRef { get; set; } = string.Empty;

        [JsonPropertyName("quantity")]
        public int Quantity { get; set; }

        [JsonPropertyName("status")]
        public string Status { get; set; } = "RECEIVED";

        [JsonPropertyName("binRange")]
        public string? BinRange { get; set; }

        [JsonPropertyName("receivedAt")]
        public DateTime ReceivedAt { get; set; }

        [JsonPropertyName("qcPassedAt")]
        public DateTime? QcPassedAt { get; set; }

        [JsonPropertyName("lockedAt")]
        public DateTime? LockedAt { get; set; }

        [JsonPropertyName("depletedAt")]
        public DateTime? DepletedAt { get; set; }

        [JsonPropertyName("itemCounts")]
        public CardStockItemCounts ItemCounts { get; set; } = new();
    }

    public class CardStockItemCounts
    {
        [JsonPropertyName("blank")]
        public int Blank { get; set; }

        [JsonPropertyName("reserved")]
        public int Reserved { get; set; }

        [JsonPropertyName("personalized")]
        public int Personalized { get; set; }

        [JsonPropertyName("shipped")]
        public int Shipped { get; set; }

        [JsonPropertyName("destroyed")]
        public int Destroyed { get; set; }
    }

    public class CardStockItemSnapshot : CardIssuanceSnapshotBase
    {
        public override string SnapshotType => "CardStockItem";

        [JsonPropertyName("itemId")]
        public long ItemId { get; set; }

        [JsonPropertyName("batchId")]
        public long BatchId { get; set; }

        [JsonPropertyName("physicalSerialRef")]
        public string? PhysicalSerialRef { get; set; }

        [JsonPropertyName("chipUid")]
        public string? ChipUid { get; set; }

        [JsonPropertyName("status")]
        public string Status { get; set; } = "BLANK";

        [JsonPropertyName("reservedForTenantId")]
        public string? ReservedForTenantId { get; set; }

        [JsonPropertyName("reservedAt")]
        public DateTime? ReservedAt { get; set; }

        [JsonPropertyName("personalizedAt")]
        public DateTime? PersonalizedAt { get; set; }

        [JsonPropertyName("shippedAt")]
        public DateTime? ShippedAt { get; set; }

        [JsonPropertyName("destroyedAt")]
        public DateTime? DestroyedAt { get; set; }

        [JsonPropertyName("issuedCardId")]
        public long? IssuedCardId { get; set; }

        [JsonPropertyName("stateHistory")]
        public List<StateTransition> StateHistory { get; set; } = new();
    }

    // ============================================================================
    // Card Issuance State Machine Snapshots
    // State: REQUESTED -> ISSUED -> ACTIVE -> SUSPENDED -> CLOSED
    // ============================================================================

    public class IssuedCardSnapshot : CardIssuanceSnapshotBase
    {
        public override string SnapshotType => "IssuedCard";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("externalCardId")]
        public Guid ExternalCardId { get; set; }

        [JsonPropertyName("maskedPan")]
        public string MaskedPan { get; set; } = string.Empty;

        [JsonPropertyName("expiryMmyy")]
        public string ExpiryMmyy { get; set; } = string.Empty;

        [JsonPropertyName("scheme")]
        public string Scheme { get; set; } = "MASTERCARD";

        [JsonPropertyName("productTier")]
        public string ProductTier { get; set; } = "WORLD_ELITE";

        [JsonPropertyName("cardType")]
        public string CardType { get; set; } = "PHYSICAL";

        [JsonPropertyName("lifecycleStatus")]
        public string LifecycleStatus { get; set; } = "ISSUED";

        [JsonPropertyName("activationStatus")]
        public string ActivationStatus { get; set; } = "NOT_ACTIVATED";

        [JsonPropertyName("pinStatus")]
        public string PinStatus { get; set; } = "UNKNOWN";

        [JsonPropertyName("cvvStatus")]
        public string CvvStatus { get; set; } = "PROCESSOR_SIDE_ONLY";

        [JsonPropertyName("cardholderKoreId")]
        public string? CardholderKoreId { get; set; }

        [JsonPropertyName("cardStockItemId")]
        public long? CardStockItemId { get; set; }

        [JsonPropertyName("limitsProfileId")]
        public long? LimitsProfileId { get; set; }

        [JsonPropertyName("mirrorGroupId")]
        public Guid? MirrorGroupId { get; set; }

        [JsonPropertyName("processorCardRef")]
        public string? ProcessorCardRef { get; set; }

        [JsonPropertyName("activatedAt")]
        public DateTime? ActivatedAt { get; set; }

        [JsonPropertyName("suspendedAt")]
        public DateTime? SuspendedAt { get; set; }

        [JsonPropertyName("closedAt")]
        public DateTime? ClosedAt { get; set; }

        [JsonPropertyName("dampeningWindowEndsAt")]
        public DateTime? DampeningWindowEndsAt { get; set; }

        [JsonPropertyName("fraudBlockAt")]
        public DateTime? FraudBlockAt { get; set; }

        [JsonPropertyName("fraudBlockReason")]
        public string? FraudBlockReason { get; set; }

        [JsonPropertyName("closureReason")]
        public string? ClosureReason { get; set; }

        [JsonPropertyName("replacementForCardId")]
        public long? ReplacementForCardId { get; set; }

        [JsonPropertyName("stateHistory")]
        public List<StateTransition> StateHistory { get; set; } = new();

        [JsonPropertyName("sentinelStatus")]
        public SentinelStatusInfo SentinelStatus { get; set; } = new();
    }

    // ============================================================================
    // Virtual Card Mirror State Machine Snapshots
    // State: NONE -> VIRTUAL_ONLY -> BOTH
    // Token State: REQUESTED -> ACTIVE -> SUSPENDED -> DEACTIVATED
    // ============================================================================

    public class VirtualCardMirrorSnapshot : CardIssuanceSnapshotBase
    {
        public override string SnapshotType => "VirtualCardMirror";

        [JsonPropertyName("virtualMirrorId")]
        public long VirtualMirrorId { get; set; }

        [JsonPropertyName("mirrorGroupId")]
        public Guid MirrorGroupId { get; set; }

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("virtualTokenRef")]
        public string? VirtualTokenRef { get; set; }

        [JsonPropertyName("walletProvisioningState")]
        public string WalletProvisioningState { get; set; } = "NOT_PROVISIONED";

        [JsonPropertyName("mirrorState")]
        public string MirrorState { get; set; } = "VIRTUAL_ONLY";

        [JsonPropertyName("tokenStatus")]
        public string TokenStatus { get; set; } = "REQUESTED";

        [JsonPropertyName("walletProvider")]
        public string? WalletProvider { get; set; }

        [JsonPropertyName("walletAccountId")]
        public string? WalletAccountId { get; set; }

        [JsonPropertyName("deviceType")]
        public string? DeviceType { get; set; }

        [JsonPropertyName("deviceName")]
        public string? DeviceName { get; set; }

        [JsonPropertyName("tokenReferenceId")]
        public string? TokenReferenceId { get; set; }

        [JsonPropertyName("tokenExpiryMmyy")]
        public string? TokenExpiryMmyy { get; set; }

        [JsonPropertyName("lastFourDpan")]
        public string? LastFourDpan { get; set; }

        [JsonPropertyName("provisionedAt")]
        public DateTime? ProvisionedAt { get; set; }

        [JsonPropertyName("activatedAt")]
        public DateTime? ActivatedAt { get; set; }

        [JsonPropertyName("suspendedAt")]
        public DateTime? SuspendedAt { get; set; }

        [JsonPropertyName("deactivatedAt")]
        public DateTime? DeactivatedAt { get; set; }

        [JsonPropertyName("stateHistory")]
        public List<StateTransition> StateHistory { get; set; } = new();
    }

    // ============================================================================
    // Vault Binding State Machine Snapshots
    // State: PROPOSED -> PENDING_ACTIVATION -> ACTIVE_BOUND -> FROZEN -> UNBOUND
    // Spending State: HARD_BLOCK -> ALLOW_LIMITED -> ALLOW
    // ============================================================================

    public class VaultInstrumentBindingSnapshot : CardIssuanceSnapshotBase
    {
        public override string SnapshotType => "VaultInstrumentBinding";

        [JsonPropertyName("bindingId")]
        public long BindingId { get; set; }

        [JsonPropertyName("vaultId")]
        public string VaultId { get; set; } = string.Empty;

        [JsonPropertyName("instrumentType")]
        public string InstrumentType { get; set; } = "CARD";

        [JsonPropertyName("issuedCardId")]
        public long IssuedCardId { get; set; }

        [JsonPropertyName("bindingState")]
        public string BindingState { get; set; } = "PROPOSED";

        [JsonPropertyName("spendingState")]
        public string SpendingState { get; set; } = "HARD_BLOCK";

        [JsonPropertyName("limitsProfileId")]
        public long? LimitsProfileId { get; set; }

        [JsonPropertyName("liquidityDirection")]
        public string LiquidityDirection { get; set; } = "VAULT_ONLY";

        [JsonPropertyName("koreId")]
        public string KoreId { get; set; } = string.Empty;

        [JsonPropertyName("lickSignatureHash")]
        public string? LickSignatureHash { get; set; }

        [JsonPropertyName("lickSignatureTimestamp")]
        public DateTime? LickSignatureTimestamp { get; set; }

        [JsonPropertyName("activatedAt")]
        public DateTime? ActivatedAt { get; set; }

        [JsonPropertyName("dampeningWindowEndsAt")]
        public DateTime? DampeningWindowEndsAt { get; set; }

        [JsonPropertyName("frozenAt")]
        public DateTime? FrozenAt { get; set; }

        [JsonPropertyName("freezeReason")]
        public string? FreezeReason { get; set; }

        [JsonPropertyName("unboundAt")]
        public DateTime? UnboundAt { get; set; }

        [JsonPropertyName("unbindReason")]
        public string? UnbindReason { get; set; }

        [JsonPropertyName("sentinelAlertId")]
        public string? SentinelAlertId { get; set; }

        [JsonPropertyName("riskScore")]
        public int? RiskScore { get; set; }

        [JsonPropertyName("autoTopupEnabled")]
        public bool AutoTopupEnabled { get; set; }

        [JsonPropertyName("autoTopupThreshold")]
        public decimal? AutoTopupThreshold { get; set; }

        [JsonPropertyName("autoTopupAmount")]
        public decimal? AutoTopupAmount { get; set; }

        [JsonPropertyName("autoTopupCurrency")]
        public string? AutoTopupCurrency { get; set; }

        [JsonPropertyName("stateHistory")]
        public List<StateTransition> StateHistory { get; set; } = new();

        [JsonPropertyName("spendingStateHistory")]
        public List<StateTransition> SpendingStateHistory { get; set; } = new();
    }

    // ============================================================================
    // Limits Profile Snapshot
    // ============================================================================

    public class LimitsProfileSnapshot : CardIssuanceSnapshotBase
    {
        public override string SnapshotType => "LimitsProfile";

        [JsonPropertyName("limitsProfileId")]
        public long LimitsProfileId { get; set; }

        [JsonPropertyName("profileName")]
        public string ProfileName { get; set; } = string.Empty;

        [JsonPropertyName("profileDescription")]
        public string? ProfileDescription { get; set; }

        [JsonPropertyName("dailyLimit")]
        public decimal DailyLimit { get; set; }

        [JsonPropertyName("perTransactionLimit")]
        public decimal PerTransactionLimit { get; set; }

        [JsonPropertyName("weeklyLimit")]
        public decimal? WeeklyLimit { get; set; }

        [JsonPropertyName("monthlyLimit")]
        public decimal? MonthlyLimit { get; set; }

        [JsonPropertyName("currency")]
        public string Currency { get; set; } = "USD";

        [JsonPropertyName("atmAllowed")]
        public bool AtmAllowed { get; set; } = true;

        [JsonPropertyName("atmDailyLimit")]
        public decimal? AtmDailyLimit { get; set; }

        [JsonPropertyName("onlineAllowed")]
        public bool OnlineAllowed { get; set; } = true;

        [JsonPropertyName("contactlessAllowed")]
        public bool ContactlessAllowed { get; set; } = true;

        [JsonPropertyName("internationalAllowed")]
        public bool InternationalAllowed { get; set; } = true;

        [JsonPropertyName("mccAllowlist")]
        public List<string>? MccAllowlist { get; set; }

        [JsonPropertyName("mccBlocklist")]
        public List<string>? MccBlocklist { get; set; }

        [JsonPropertyName("geoRules")]
        public GeoRulesConfig? GeoRules { get; set; }

        [JsonPropertyName("velocityRules")]
        public VelocityRulesConfig? VelocityRules { get; set; }

        [JsonPropertyName("isDefault")]
        public bool IsDefault { get; set; }

        [JsonPropertyName("isActive")]
        public bool IsActive { get; set; } = true;
    }

    // ============================================================================
    // Supporting Types
    // ============================================================================

    public class StateTransition
    {
        [JsonPropertyName("fromState")]
        public string? FromState { get; set; }

        [JsonPropertyName("toState")]
        public string ToState { get; set; } = string.Empty;

        [JsonPropertyName("timestamp")]
        public DateTime Timestamp { get; set; }

        [JsonPropertyName("eventId")]
        public string? EventId { get; set; }

        [JsonPropertyName("reason")]
        public string? Reason { get; set; }

        [JsonPropertyName("actorId")]
        public string? ActorId { get; set; }

        [JsonPropertyName("lickSignatureHash")]
        public string? LickSignatureHash { get; set; }
    }

    public class SentinelStatusInfo
    {
        [JsonPropertyName("isDampeningActive")]
        public bool IsDampeningActive { get; set; }

        [JsonPropertyName("dampeningEndsAt")]
        public DateTime? DampeningEndsAt { get; set; }

        [JsonPropertyName("riskScore")]
        public int RiskScore { get; set; }

        [JsonPropertyName("hasActiveAlerts")]
        public bool HasActiveAlerts { get; set; }

        [JsonPropertyName("activeAlertIds")]
        public List<string>? ActiveAlertIds { get; set; }

        [JsonPropertyName("isKillSwitchActive")]
        public bool IsKillSwitchActive { get; set; }

        [JsonPropertyName("lastRiskAssessmentAt")]
        public DateTime? LastRiskAssessmentAt { get; set; }
    }

    public class GeoRulesConfig
    {
        [JsonPropertyName("allowedCountries")]
        public List<string>? AllowedCountries { get; set; }

        [JsonPropertyName("blockedCountries")]
        public List<string>? BlockedCountries { get; set; }

        [JsonPropertyName("allowedRegions")]
        public List<string>? AllowedRegions { get; set; }

        [JsonPropertyName("blockedRegions")]
        public List<string>? BlockedRegions { get; set; }

        [JsonPropertyName("homeCountry")]
        public string? HomeCountry { get; set; }

        [JsonPropertyName("requireTravelNotification")]
        public bool RequireTravelNotification { get; set; }
    }

    public class VelocityRulesConfig
    {
        [JsonPropertyName("maxTransactionsPerHour")]
        public int? MaxTransactionsPerHour { get; set; }

        [JsonPropertyName("maxTransactionsPerDay")]
        public int? MaxTransactionsPerDay { get; set; }

        [JsonPropertyName("maxAmountPerHour")]
        public decimal? MaxAmountPerHour { get; set; }

        [JsonPropertyName("maxDeclinedTransactionsPerHour")]
        public int? MaxDeclinedTransactionsPerHour { get; set; }

        [JsonPropertyName("maxUniqueCountriesPerDay")]
        public int? MaxUniqueCountriesPerDay { get; set; }

        [JsonPropertyName("maxUniqueMerchantsPerHour")]
        public int? MaxUniqueMerchantsPerHour { get; set; }

        [JsonPropertyName("cooldownPeriodMinutes")]
        public int? CooldownPeriodMinutes { get; set; }
    }

    // ============================================================================
    // Aggregate Root for Event Sourcing
    // ============================================================================

    public class CardIssuanceAggregate
    {
        [JsonPropertyName("id")]
        public string Id { get; set; } = string.Empty;

        [JsonPropertyName("partitionKey")]
        public string PartitionKey { get; set; } = string.Empty;

        [JsonPropertyName("aggregateType")]
        public string AggregateType { get; set; } = string.Empty;

        [JsonPropertyName("aggregateId")]
        public string AggregateId { get; set; } = string.Empty;

        [JsonPropertyName("version")]
        public long Version { get; set; }

        [JsonPropertyName("snapshotVersion")]
        public long SnapshotVersion { get; set; }

        [JsonPropertyName("lastEventId")]
        public string? LastEventId { get; set; }

        [JsonPropertyName("lastEventTimestamp")]
        public DateTime? LastEventTimestamp { get; set; }

        [JsonPropertyName("programCode")]
        public string ProgramCode { get; set; } = "KOREONE_GLOBAL_BLACK_WE";

        [JsonPropertyName("createdAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [JsonPropertyName("updatedAt")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }
}
