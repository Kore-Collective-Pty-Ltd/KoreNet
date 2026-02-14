using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CorePlatform
{
    [Table("tenant_provisions")]
    public class TenantProvisionEntity
    {
        [Key]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string InstitutionName { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string BankSlug { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string PrimaryDomain { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AdminDomain { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        [Column(TypeName = "jsonb")]
        public string DirectoryListing { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string OnboardingPortals { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string DnsRecords { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string TlsCertificates { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string IngressConfig { get; set; } = "{}";

        [MaxLength(64)]
        public string ProvisionedBy { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ActivatedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("tenant_credentials")]
    public class TenantCredentialEntity
    {
        [Key]
        [MaxLength(64)]
        public string CredentialId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string CredentialType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AdminEmail { get; set; } = string.Empty;

        [MaxLength(256)]
        public string AdminName { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string JwtConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string MtlsCertificateInfo { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string LickSignatureConfig { get; set; } = "{}";

        public bool MfaEnabled { get; set; } = true;

        public bool DeviceTrustEnabled { get; set; } = true;

        [Column(TypeName = "jsonb")]
        public string IpAllowlist { get; set; } = "[]";

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
        public DateTime? RevokedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("rail_provisions")]
    public class RailProvisionEntity
    {
        [Key]
        [MaxLength(64)]
        public string RailId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RailType { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string RailName { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "provisioning";

        [Column(TypeName = "jsonb")]
        public string ConnectionConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string Capabilities { get; set; } = "{}";

        public bool UipPropagation { get; set; } = true;
        public bool UetrPropagation { get; set; } = true;
        public bool UniversalLedgerMapping { get; set; } = true;
        public bool RealTimeSync { get; set; } = true;
        public bool BackfillSync { get; set; } = true;
        public bool Reconciliation { get; set; } = true;
        public bool DriftDetection { get; set; } = true;
        public bool Replay { get; set; } = true;
        public bool Idempotency { get; set; } = true;

        [Column(TypeName = "jsonb")]
        public string SyncState { get; set; } = "{}";

        [MaxLength(64)]
        public string LastSyncStatus { get; set; } = string.Empty;

        public DateTime? LastSyncAt { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("settlement_configurations")]
    public class SettlementConfigurationEntity
    {
        [Key]
        [MaxLength(64)]
        public string ConfigId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RailId { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string SettlementWindows { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string CutoffTimes { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string CurrencyMappings { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string CounterpartyMappings { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string RoutingLogic { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string CapabilityFlags { get; set; } = "{}";

        [MaxLength(16)]
        public string DefaultCurrency { get; set; } = "USD";

        [MaxLength(64)]
        public string SettlementMode { get; set; } = "real_time";

        public int Version { get; set; } = 1;

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("config_map_entries")]
    public class ConfigMapEntryEntity
    {
        [Key]
        [MaxLength(64)]
        public string EntryId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ConfigType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string ConfigKey { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string ConfigValue { get; set; } = "{}";

        public int Version { get; set; } = 1;

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        [MaxLength(256)]
        public string ModifiedBy { get; set; } = string.Empty;

        [MaxLength(512)]
        public string ChangeReason { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string PreviousValue { get; set; } = "{}";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("module_registrations")]
    public class ModuleRegistrationEntity
    {
        [Key]
        [MaxLength(64)]
        public string ModuleId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ModuleName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ModuleType { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Version { get; set; } = "7.7.7";

        [MaxLength(32)]
        public string Status { get; set; } = "registered";

        [Column(TypeName = "jsonb")]
        public string Configuration { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string Metrics { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string HealthStatus { get; set; } = "{}";

        [MaxLength(256)]
        public string Endpoint { get; set; } = string.Empty;

        public DateTime RegisteredAt { get; set; } = DateTime.UtcNow;
        public DateTime? LastHeartbeatAt { get; set; }
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("report_subscriptions")]
    public class ReportSubscriptionEntity
    {
        [Key]
        [MaxLength(64)]
        public string SubscriptionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ReportName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ReportType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Schedule { get; set; } = "daily";

        [Column(TypeName = "jsonb")]
        public string Recipients { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Filters { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string Parameters { get; set; } = "{}";

        [MaxLength(32)]
        public string OutputFormat { get; set; } = "pdf";

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        public DateTime? LastGeneratedAt { get; set; }
        public DateTime? NextScheduledAt { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("report_artifacts")]
    public class ReportArtifactEntity
    {
        [Key]
        [MaxLength(64)]
        public string ArtifactId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string SubscriptionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ReportName { get; set; } = string.Empty;

        [MaxLength(32)]
        public string OutputFormat { get; set; } = "pdf";

        [MaxLength(512)]
        public string StoragePath { get; set; } = string.Empty;

        public long FileSizeBytes { get; set; }

        [MaxLength(32)]
        public string Status { get; set; } = "generated";

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("sentinel_chat_conversations")]
    public class SentinelChatConversationEntity
    {
        [Key]
        [MaxLength(64)]
        public string ConversationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string UserId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Persona { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        [MaxLength(64)]
        public string AssignedTo { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Priority { get; set; } = "normal";

        public bool IsEscalated { get; set; }

        [MaxLength(256)]
        public string EscalatedTo { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Subject { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string Tags { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string RbacContext { get; set; } = "{}";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ClosedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("sentinel_chat_messages")]
    public class SentinelChatMessageEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ConversationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string SenderId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string SenderType { get; set; } = string.Empty;

        [Required]
        public string Content { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string Attachments { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Metadata { get; set; } = "{}";

        public DateTime SentAt { get; set; } = DateTime.UtcNow;
        public DateTime? ReadAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("sre_slo_definitions")]
    public class SreSloDefinitionEntity
    {
        [Key]
        [MaxLength(64)]
        public string SloId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ServiceName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string MetricName { get; set; } = string.Empty;

        [Column(TypeName = "decimal(10,4)")]
        public decimal TargetValue { get; set; }

        [MaxLength(16)]
        public string TargetUnit { get; set; } = "percent";

        [Column(TypeName = "decimal(10,4)")]
        public decimal CurrentValue { get; set; }

        [MaxLength(32)]
        public string Status { get; set; } = "healthy";

        [Column(TypeName = "jsonb")]
        public string AlertConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ErrorBudget { get; set; } = "{}";

        public int WindowDays { get; set; } = 30;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("sre_metrics_snapshots")]
    public class SreMetricsSnapshotEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ServiceName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string MetricName { get; set; } = string.Empty;

        [Column(TypeName = "decimal(18,6)")]
        public decimal Value { get; set; }

        [Column(TypeName = "jsonb")]
        public string Labels { get; set; } = "{}";

        public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("rail_maturity_scores")]
    public class RailMaturityScoreEntity
    {
        [Key]
        [MaxLength(64)]
        public string ScoreId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RailId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(5,2)")]
        public decimal OverallScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal ConnectivityScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal RealTimeCapabilityScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal SecurityScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal SyncReliabilityScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal ObservabilityScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal AutomationScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal ResilienceScore { get; set; }

        [Column(TypeName = "jsonb")]
        public string DimensionDetails { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string Roadmap { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string QuickWins { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string MediumUpgrades { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string ArchitectureUpgrades { get; set; } = "[]";

        public int Version { get; set; } = 1;

        public DateTime ScoredAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("platform_audit_trail")]
    public class PlatformAuditTrailEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string Actor { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string EventData { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string PreviousState { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string NewState { get; set; } = "{}";

        [MaxLength(64)]
        public string IpAddress { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    }

    [Table("playbook_documents")]
    public class PlaybookDocumentEntity
    {
        [Key]
        [MaxLength(64)]
        public string DocumentId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string Slug { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string Title { get; set; } = string.Empty;

        [Required]
        public string Content { get; set; } = string.Empty;

        [MaxLength(128)]
        public string ContentHash { get; set; } = string.Empty;

        public int Version { get; set; } = 1;

        [MaxLength(32)]
        public string Status { get; set; } = "draft";

        [MaxLength(64)]
        public string Category { get; set; } = "operations";

        [Column(TypeName = "jsonb")]
        public string Tags { get; set; } = "[]";

        [MaxLength(512)]
        public string ChangeReason { get; set; } = string.Empty;

        [MaxLength(256)]
        public string ModifiedBy { get; set; } = string.Empty;

        public DateTime? LastSyncedAt { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("playbook_audit_entries")]
    public class PlaybookAuditEntity
    {
        [Key]
        [MaxLength(64)]
        public string AuditId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string DocumentSlug { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Action { get; set; } = string.Empty;

        [MaxLength(256)]
        public string ActorId { get; set; } = string.Empty;

        [MaxLength(32)]
        public string ActorType { get; set; } = "user";

        public int Version { get; set; }

        [MaxLength(128)]
        public string ContentHash { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string Details { get; set; } = "{}";

        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }
}
