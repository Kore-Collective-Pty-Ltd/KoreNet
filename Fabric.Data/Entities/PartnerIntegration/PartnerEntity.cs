using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.PartnerIntegration
{
    [Table("partners")]
    public class PartnerEntity
    {
        [Key]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string OrganizationName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string IntegrationType { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "provisioning";

        [MaxLength(32)]
        public string Tier { get; set; } = "standard";

        [Column(TypeName = "jsonb")]
        public string TargetPlatforms { get; set; } = "[]"; // KoreNet, KoreNation, or both

        [Column(TypeName = "jsonb")]
        public string PlatformCapabilities { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string PlatformPermissions { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string PlatformIntegrations { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string PlatformEndpoints { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string PlatformRateLimits { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ApiCredentials { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string WebhookEndpoints { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string SigningKeys { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string AllowedScopes { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string RateLimits { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string IpAllowlist { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string EndpointRestrictions { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string PermissionTiers { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ContactMatrix { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string EnabledModules { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string IntegrationConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string CompliancePosture { get; set; } = "{}";

        [Column(TypeName = "decimal(5,2)")]
        public decimal MaturityScore { get; set; }

        [Column(TypeName = "jsonb")]
        public string MaturityDetails { get; set; } = "{}";

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScoreKoreNet { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScoreKoreNation { get; set; }

        [Column(TypeName = "jsonb")]
        public string RiskDetails { get; set; } = "{}";

        public bool SandboxEnabled { get; set; } = true;

        [MaxLength(256)]
        public string SandboxEndpoint { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ActivatedAt { get; set; }
        public DateTime? SuspendedAt { get; set; }
        public DateTime? DeactivatedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("partner_credentials")]
    public class PartnerCredentialEntity
    {
        [Key]
        [MaxLength(64)]
        public string CredentialId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string CredentialType { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Platform { get; set; } = string.Empty; // KoreNet, KoreNation, or unified

        [Column(TypeName = "jsonb")]
        public string PlatformScopes { get; set; } = "[]"; // platform-restricted claims

        [Column(TypeName = "jsonb")]
        public string PlatformSigningKeys { get; set; } = "{}";

        [MaxLength(4096)]
        public string CredentialValue { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string Metadata { get; set; } = "{}";

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
        public DateTime? RevokedAt { get; set; }
        public DateTime? LastUsedAt { get; set; }
        public DateTime? LastRotatedAt { get; set; }

        public int UsageCount { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("PartnerId")]
        public PartnerEntity? Partner { get; set; }
    }

    [Table("partner_integrations")]
    public class PartnerIntegrationEntity
    {
        [Key]
        [MaxLength(64)]
        public string IntegrationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Platform { get; set; } = string.Empty; // KoreNet or KoreNation

        [Required]
        [MaxLength(64)]
        public string IntegrationType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Protocol { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Endpoint { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "configuring";

        [Column(TypeName = "jsonb")]
        public string SchemaMapping { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string TransformationRules { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string ValidationRules { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string NormalizationConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string SyncConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string HealthStatus { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string Metrics { get; set; } = "{}";

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? LastSyncAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("PartnerId")]
        public PartnerEntity? Partner { get; set; }
    }

    [Table("partner_sync_events")]
    public class PartnerSyncEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string IntegrationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string SyncType { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Direction { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        public long RecordsProcessed { get; set; }
        public long RecordsFailed { get; set; }

        [Column(TypeName = "jsonb")]
        public string ErrorDetails { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string DriftReport { get; set; } = "{}";

        public DateTime StartedAt { get; set; } = DateTime.UtcNow;
        public DateTime? CompletedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("partner_maturity_scores")]
    public class PartnerMaturityScoreEntity
    {
        [Key]
        [MaxLength(64)]
        public string ScoreId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(5,2)")]
        public decimal OverallScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal SecurityPostureScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal UptimeScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal LatencyScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal SchemaComplianceScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal ReliabilityScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal AutomationScore { get; set; }

        [Column(TypeName = "jsonb")]
        public string ScoreBreakdown { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string UpgradeRoadmap { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Recommendations { get; set; } = "[]";

        public DateTime ScoredAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("PartnerId")]
        public PartnerEntity? Partner { get; set; }
    }

    [Table("partner_risk_assessments")]
    public class PartnerRiskAssessmentEntity
    {
        [Key]
        [MaxLength(64)]
        public string AssessmentId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(5,2)")]
        public decimal OverallRiskScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScoreKoreNet { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScoreKoreNation { get; set; }

        [MaxLength(32)]
        public string Platform { get; set; } = string.Empty;

        [Column(TypeName = "decimal(5,2)")]
        public decimal BehaviorScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal UptimeScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal AnomalyScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal SchemaViolationScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal IncidentScore { get; set; }

        [Column(TypeName = "jsonb")]
        public string RiskFactors { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Mitigations { get; set; } = "[]";

        [MaxLength(32)]
        public string RiskLevel { get; set; } = "low";

        public DateTime AssessedAt { get; set; } = DateTime.UtcNow;

        public DateTime? NextAssessmentAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("PartnerId")]
        public PartnerEntity? Partner { get; set; }
    }

    [Table("partner_audit_trail")]
    public class PartnerAuditTrailEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string Actor { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string EventData { get; set; } = "{}";

        [MaxLength(64)]
        public string IpAddress { get; set; } = string.Empty;

        [MaxLength(256)]
        public string UserAgent { get; set; } = string.Empty;

        [MaxLength(64)]
        public string CorrelationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public bool IsImmutable { get; set; } = true;

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

        public DateTime RetentionExpiresAt { get; set; } = DateTime.UtcNow.AddDays(2555);
    }

    [Table("partner_compliance_mappings")]
    public class PartnerComplianceMappingEntity
    {
        [Key]
        [MaxLength(64)]
        public string MappingId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Framework { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ControlId { get; set; } = string.Empty;

        [MaxLength(256)]
        public string ControlDescription { get; set; } = string.Empty;

        [MaxLength(32)]
        public string ComplianceStatus { get; set; } = "pending";

        [Column(TypeName = "jsonb")]
        public string Evidence { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string GapAnalysis { get; set; } = "{}";

        public DateTime? LastAssessedAt { get; set; }
        public DateTime? NextReviewAt { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("PartnerId")]
        public PartnerEntity? Partner { get; set; }
    }

    [Table("partner_metrics_snapshots")]
    public class PartnerMetricsSnapshotEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string IntegrationId { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Platform { get; set; } = string.Empty;

        [Column(TypeName = "decimal(10,2)")]
        public decimal ApiLatencyMs { get; set; }

        [Column(TypeName = "decimal(5,4)")]
        public decimal ErrorRate { get; set; }

        public long ThroughputRpm { get; set; }

        public long RetryCount { get; set; }

        [MaxLength(32)]
        public string HealthStatus { get; set; } = "healthy";

        [Column(TypeName = "jsonb")]
        public string DetailedMetrics { get; set; } = "{}";

        public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
    }
}
