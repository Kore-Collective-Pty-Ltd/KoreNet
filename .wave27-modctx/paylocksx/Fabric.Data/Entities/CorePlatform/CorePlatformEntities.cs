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

        [Column(TypeName = "nvarchar(max)")]
        public string DirectoryListing { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string OnboardingPortals { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string DnsRecords { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
        public string TlsCertificates { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string JwtConfig { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string MtlsCertificateInfo { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string LickSignatureConfig { get; set; } = "{}";

        public bool MfaEnabled { get; set; } = true;

        public bool DeviceTrustEnabled { get; set; } = true;

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string ConnectionConfig { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string SettlementWindows { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string CutoffTimes { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string CurrencyMappings { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string CounterpartyMappings { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string RoutingLogic { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string ConfigValue { get; set; } = "{}";

        public int Version { get; set; } = 1;

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        [MaxLength(256)]
        public string ModifiedBy { get; set; } = string.Empty;

        [MaxLength(512)]
        public string ChangeReason { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string Configuration { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string Metrics { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string Recipients { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
        public string Filters { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string Tags { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string Attachments { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string AlertConfig { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string DimensionDetails { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string Roadmap { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string QuickWins { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
        public string MediumUpgrades { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string EventData { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string PreviousState { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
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

        [Column(TypeName = "nvarchar(max)")]
        public string Details { get; set; } = "{}";

        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    [Table("zero_trust_policies")]
    public class ZeroTrustPolicyEntity
    {
        [Key]
        [MaxLength(64)]
        public string PolicyId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string PolicyName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string PolicyType { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string Rules { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string DeviceFingerprints { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
        public string GeoVelocityConfig { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string BehavioralBaseline { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string PrivilegeAnomalyConfig { get; set; } = "{}";

        public bool ContinuousAuthEnabled { get; set; } = true;

        public int ReauthIntervalMinutes { get; set; } = 15;

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        public int Version { get; set; } = 1;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("security_events")]
    public class SecurityEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Severity { get; set; } = "info";

        [MaxLength(256)]
        public string ActorId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string SourceIp { get; set; } = string.Empty;

        [MaxLength(128)]
        public string DeviceFingerprint { get; set; } = string.Empty;

        [MaxLength(64)]
        public string GeoLocation { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string EventData { get; set; } = "{}";

        [MaxLength(32)]
        public string Resolution { get; set; } = "pending";

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("credential_lifecycle_entries")]
    public class CredentialLifecycleEntity
    {
        [Key]
        [MaxLength(64)]
        public string EntryId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string CredentialId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Action { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Reason { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PreviousStatus { get; set; } = string.Empty;

        [MaxLength(64)]
        public string NewStatus { get; set; } = string.Empty;

        public DateTime? ScheduledAt { get; set; }
        public DateTime? ExecutedAt { get; set; }
        public DateTime? NextRotationAt { get; set; }

        [MaxLength(256)]
        public string InitiatedBy { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("risk_assessments")]
    public class RiskAssessmentEntity
    {
        [Key]
        [MaxLength(64)]
        public string AssessmentId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string SubjectType { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string SubjectId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(5,2)")]
        public decimal OverallRiskScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal JurisdictionScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal BehaviorScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal AnomalyScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal DocumentScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal IpReputationScore { get; set; }

        [Required]
        [MaxLength(32)]
        public string Decision { get; set; } = "review";

        [Column(TypeName = "nvarchar(max)")]
        public string Factors { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string Recommendations { get; set; } = "[]";

        public int Version { get; set; } = 1;

        public DateTime AssessedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("threat_defense_events")]
    public class ThreatDefenseEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ThreatType { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Severity { get; set; } = "medium";

        [MaxLength(64)]
        public string SourceIp { get; set; } = string.Empty;

        [MaxLength(256)]
        public string RequestPath { get; set; } = string.Empty;

        [MaxLength(128)]
        public string PayloadSignature { get; set; } = string.Empty;

        [MaxLength(128)]
        public string Nonce { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string ThreatDetails { get; set; } = "{}";

        [Required]
        [MaxLength(32)]
        public string Action { get; set; } = "blocked";

        public bool CircuitBreakerTripped { get; set; }

        public DateTime DetectedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("compliance_policies")]
    public class CompliancePolicyEntity
    {
        [Key]
        [MaxLength(64)]
        public string PolicyId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Framework { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ControlId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string ControlName { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Description { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "not_assessed";

        [Column(TypeName = "nvarchar(max)")]
        public string Evidence { get; set; } = "[]";

        [Column(TypeName = "nvarchar(max)")]
        public string MappedControls { get; set; } = "{}";

        [MaxLength(256)]
        public string Assessor { get; set; } = string.Empty;

        public DateTime? LastAssessedAt { get; set; }
        public DateTime? NextAssessmentAt { get; set; }

        public int Version { get; set; } = 1;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("orchestration_events")]
    public class OrchestrationEventEntity
    {
        [Key]
        [MaxLength(64)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string WorkflowType { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string WorkflowId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string StepName { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        [Column(TypeName = "nvarchar(max)")]
        public string Input { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string Output { get; set; } = "{}";

        [MaxLength(512)]
        public string ErrorMessage { get; set; } = string.Empty;

        public int RetryCount { get; set; }

        public DateTime StartedAt { get; set; } = DateTime.UtcNow;
        public DateTime? CompletedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("governance_audit_logs")]
    public class GovernanceAuditLogEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Category { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string Actor { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ResourceType { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ResourceId { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string EventData { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string PreviousState { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string NewState { get; set; } = "{}";

        [MaxLength(64)]
        public string IpAddress { get; set; } = string.Empty;

        [MaxLength(256)]
        public string UserAgent { get; set; } = string.Empty;

        public bool Immutable { get; set; } = true;

        public int RetentionDays { get; set; } = 2555;

        [Required]
        [MaxLength(128)]
        public string IntegrityHash { get; set; } = string.Empty;

        [MaxLength(128)]
        public string PreviousHash { get; set; } = string.Empty;

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

        public DateTime RetainUntil { get; set; } = DateTime.UtcNow.AddDays(2555);
    }

    [Table("reliability_events")]
    public class ReliabilityEventEntity
    {
        [Key]
        [MaxLength(64)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ServiceName { get; set; } = string.Empty;

        [Column(TypeName = "nvarchar(max)")]
        public string ReplayData { get; set; } = "{}";

        [MaxLength(128)]
        public string CorrelationId { get; set; } = string.Empty;

        [MaxLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "recorded";

        public bool IsReplayed { get; set; }
        public int ReplayCount { get; set; }

        [MaxLength(64)]
        public string FailoverTarget { get; set; } = string.Empty;

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
        public DateTime? ReplayedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("optimization_recommendations")]
    public class OptimizationRecommendationEntity
    {
        [Key]
        [MaxLength(64)]
        public string RecommendationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Category { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string Title { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Impact { get; set; } = "medium";

        [Required]
        [MaxLength(32)]
        public string Effort { get; set; } = "medium";

        [Column(TypeName = "nvarchar(max)")]
        public string Metrics { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string CongestionForecast { get; set; } = "{}";

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        public int Priority { get; set; }

        public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ResolvedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("validation_gate_results")]
    public class ValidationGateResultEntity
    {
        [Key]
        [MaxLength(64)]
        public string ResultId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string GateName { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Result { get; set; } = "pending";

        public bool MonitoringLive { get; set; }
        public bool LogsVerified { get; set; }
        public bool SecurityActive { get; set; }
        public bool RailsValidated { get; set; }
        public bool FailoverTested { get; set; }
        public bool ReportingActive { get; set; }

        [Column(TypeName = "nvarchar(max)")]
        public string CheckDetails { get; set; } = "{}";

        [Column(TypeName = "nvarchar(max)")]
        public string Blockers { get; set; } = "[]";

        [MaxLength(256)]
        public string ValidatedBy { get; set; } = string.Empty;

        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }
}
