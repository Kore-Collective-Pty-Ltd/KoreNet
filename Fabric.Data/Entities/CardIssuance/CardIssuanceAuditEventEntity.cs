using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Security.Cryptography;

namespace Fabric.Data.Entities.CardIssuance
{
    /// <summary>
    /// Immutable audit event for card issuance operations.
    /// All actions are auditable and non-repudiable with LICK signature.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    [Table("card_issuance_audit_events")]
    public class CardIssuanceAuditEventEntity
    {
        [Key]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("event_id")]
        [MaxLength(100)]
        public string EventId { get; set; } = Guid.NewGuid().ToString();

        [Required]
        [Column("event_type")]
        [MaxLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [Column("subject_type")]
        [MaxLength(50)]
        public string SubjectType { get; set; } = string.Empty;

        [Required]
        [Column("subject_id")]
        [MaxLength(100)]
        public string SubjectId { get; set; } = string.Empty;

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("causation_id")]
        public Guid? CausationId { get; set; }

        [Required]
        [Column("payload_json")]
        public string PayloadJson { get; set; } = "{}";

        [Column("previous_state_json")]
        public string? PreviousStateJson { get; set; }

        [Column("new_state_json")]
        public string? NewStateJson { get; set; }

        [Column("actor_id")]
        [MaxLength(100)]
        public string? ActorId { get; set; }

        [Column("actor_type")]
        [MaxLength(50)]
        public string? ActorType { get; set; }

        [Column("actor_ip_address")]
        [MaxLength(50)]
        public string? ActorIpAddress { get; set; }

        [Column("actor_user_agent")]
        [MaxLength(500)]
        public string? ActorUserAgent { get; set; }

        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        [Column("lick_signature_timestamp")]
        public DateTime? LickSignatureTimestamp { get; set; }

        [Column("lick_variant")]
        [MaxLength(100)]
        public string? LickVariant { get; set; }

        [Column("sentinel_trace_id")]
        [MaxLength(100)]
        public string? SentinelTraceId { get; set; }

        [Column("krpt_route")]
        [MaxLength(200)]
        public string? KrptRoute { get; set; }

        [Column("idempotency_key")]
        [MaxLength(100)]
        public string? IdempotencyKey { get; set; }

        [Column("program_code")]
        [MaxLength(100)]
        public string? ProgramCode { get; set; }

        [Column("vault_id")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        [Column("issued_card_id")]
        public long? IssuedCardId { get; set; }

        [Column("risk_score")]
        public int? RiskScore { get; set; }

        [Column("risk_factors_json")]
        public string? RiskFactorsJson { get; set; }

        [Column("compliance_flags_json")]
        public string? ComplianceFlagsJson { get; set; }

        [Column("blockchain_anchor_hash")]
        [MaxLength(128)]
        public string? BlockchainAnchorHash { get; set; }

        [Column("blockchain_anchor_timestamp")]
        public DateTime? BlockchainAnchorTimestamp { get; set; }

        [Column("blockchain_network")]
        [MaxLength(50)]
        public string? BlockchainNetwork { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        // Navigation property
        [ForeignKey("IssuedCardId")]
        public virtual IssuedCardEntity? IssuedCard { get; set; }
    }

    /// <summary>
    /// Card issuance audit event types
    /// </summary>
    public static class CardIssuanceAuditEventType
    {
        // Card Stock Events
        public const string BATCH_RECEIVED = "BATCH_RECEIVED";
        public const string BATCH_QC_PASSED = "BATCH_QC_PASSED";
        public const string BATCH_LOCKED = "BATCH_LOCKED";
        public const string BATCH_DEPLETED = "BATCH_DEPLETED";
        public const string STOCK_ITEM_RESERVED = "STOCK_ITEM_RESERVED";
        public const string STOCK_ITEM_PERSONALIZED = "STOCK_ITEM_PERSONALIZED";
        public const string STOCK_ITEM_SHIPPED = "STOCK_ITEM_SHIPPED";
        public const string STOCK_ITEM_DESTROYED = "STOCK_ITEM_DESTROYED";

        // Card Issuance Events
        public const string CARD_REQUESTED = "CARD_REQUESTED";
        public const string CARD_ISSUED = "CARD_ISSUED";
        public const string CARD_ACTIVATED = "CARD_ACTIVATED";
        public const string CARD_SUSPENDED = "CARD_SUSPENDED";
        public const string CARD_UNSUSPENDED = "CARD_UNSUSPENDED";
        public const string CARD_CLOSED = "CARD_CLOSED";
        public const string CARD_REPLACED = "CARD_REPLACED";

        // PIN Events
        public const string PIN_SET_INITIATED = "PIN_SET_INITIATED";
        public const string PIN_SET_COMPLETED = "PIN_SET_COMPLETED";
        public const string PIN_CHANGE_INITIATED = "PIN_CHANGE_INITIATED";
        public const string PIN_CHANGE_COMPLETED = "PIN_CHANGE_COMPLETED";
        public const string PIN_RESET_INITIATED = "PIN_RESET_INITIATED";
        public const string PIN_RESET_COMPLETED = "PIN_RESET_COMPLETED";

        // Virtual Card Events
        public const string VIRTUAL_CARD_CREATED = "VIRTUAL_CARD_CREATED";
        public const string VIRTUAL_CARD_PROVISIONED = "VIRTUAL_CARD_PROVISIONED";
        public const string VIRTUAL_CARD_SUSPENDED = "VIRTUAL_CARD_SUSPENDED";
        public const string VIRTUAL_CARD_DEACTIVATED = "VIRTUAL_CARD_DEACTIVATED";
        public const string VIRTUAL_TOKEN_SUSPENDED = "VIRTUAL_TOKEN_SUSPENDED";
        public const string VIRTUAL_TOKEN_REACTIVATED = "VIRTUAL_TOKEN_REACTIVATED";
        public const string VIRTUAL_TOKEN_DEACTIVATED = "VIRTUAL_TOKEN_DEACTIVATED";
        public const string MIRROR_GROUP_CREATED = "MIRROR_GROUP_CREATED";
        public const string MIRROR_GROUP_MERGED = "MIRROR_GROUP_MERGED";

        // Vault Binding Events
        public const string VAULT_BINDING_PROPOSED = "VAULT_BINDING_PROPOSED";
        public const string VAULT_BINDING_PENDING = "VAULT_BINDING_PENDING";
        public const string VAULT_BINDING_ACTIVATED = "VAULT_BINDING_ACTIVATED";
        public const string VAULT_BINDING_FROZEN = "VAULT_BINDING_FROZEN";
        public const string VAULT_BINDING_UNFROZEN = "VAULT_BINDING_UNFROZEN";
        public const string VAULT_BINDING_UNBOUND = "VAULT_BINDING_UNBOUND";

        // Limits Events
        public const string LIMITS_PROFILE_CREATED = "LIMITS_PROFILE_CREATED";
        public const string LIMITS_PROFILE_UPDATED = "LIMITS_PROFILE_UPDATED";
        public const string LIMITS_PROFILE_APPLIED = "LIMITS_PROFILE_APPLIED";
        public const string LIMITS_PROFILE_REMOVED = "LIMITS_PROFILE_REMOVED";

        // Spending & Auto-Topup Events
        public const string SPENDING_STATE_UPDATED = "SPENDING_STATE_UPDATED";
        public const string AUTO_TOPUP_CONFIGURED = "AUTO_TOPUP_CONFIGURED";

        // Security Events
        public const string FRAUD_ALERT_TRIGGERED = "FRAUD_ALERT_TRIGGERED";
        public const string FRAUD_BLOCK_APPLIED = "FRAUD_BLOCK_APPLIED";
        public const string FRAUD_BLOCK_REMOVED = "FRAUD_BLOCK_REMOVED";
        public const string SENTINEL_KILL_SWITCH = "SENTINEL_KILL_SWITCH";
        public const string LICK_AUTHORIZATION_REQUIRED = "LICK_AUTHORIZATION_REQUIRED";
        public const string LICK_AUTHORIZATION_GRANTED = "LICK_AUTHORIZATION_GRANTED";
        public const string LICK_AUTHORIZATION_DENIED = "LICK_AUTHORIZATION_DENIED";
    }

    /// <summary>
    /// Audit event subject types
    /// </summary>
    public static class CardIssuanceAuditSubjectType
    {
        public const string CARD_STOCK_BATCH = "CARD_STOCK_BATCH";
        public const string CARD_STOCK_ITEM = "CARD_STOCK_ITEM";
        public const string ISSUED_CARD = "ISSUED_CARD";
        public const string VIRTUAL_CARD_MIRROR = "VIRTUAL_CARD_MIRROR";
        public const string VAULT_INSTRUMENT_BINDING = "VAULT_INSTRUMENT_BINDING";
        public const string LIMITS_PROFILE = "LIMITS_PROFILE";
        public const string PROGRAM = "PROGRAM";
    }

    /// <summary>
    /// Actor types for audit events
    /// </summary>
    public static class CardIssuanceAuditActorType
    {
        public const string USER = "USER";
        public const string SYSTEM = "SYSTEM";
        public const string PROCESSOR = "PROCESSOR";
        public const string SENTINEL = "SENTINEL";
        public const string SCHEDULER = "SCHEDULER";
        public const string API = "API";
    }
}
