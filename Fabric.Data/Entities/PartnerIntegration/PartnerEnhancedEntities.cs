using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.PartnerIntegration
{
    [Table("partner_lick_signatures")]
    public class PartnerLickSignatureEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string LickVariant { get; set; } = string.Empty;

        [Required]
        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string SignedData { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AuthorizedBy { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "active";

        [MaxLength(128)]
        public string OperationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string KeyDomain { get; set; } = string.Empty;

        [MaxLength(64)]
        public string Platform { get; set; } = string.Empty;

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ValidatedAt { get; set; }

        public DateTime? ExpiredAt { get; set; }

        public DateTime? RevokedAt { get; set; }

        [ForeignKey("ApplicationId")]
        public PartnerApplicationEntity? Application { get; set; }
    }

    [Table("partner_uv_checks")]
    public class PartnerUvCheckEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string UvVariant { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Result { get; set; } = "pending";

        [MaxLength(1024)]
        public string Details { get; set; } = string.Empty;

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskContribution { get; set; }

        [MaxLength(256)]
        public string DataSource { get; set; } = string.Empty;

        [MaxLength(128)]
        public string CheckedBy { get; set; } = string.Empty;

        [MaxLength(64)]
        public string Platform { get; set; } = string.Empty;

        public DateTime CheckedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ExpiresAt { get; set; }

        [ForeignKey("ApplicationId")]
        public PartnerApplicationEntity? Application { get; set; }
    }

    [Table("partner_cross_integration_events")]
    public class PartnerCrossIntegrationEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string TargetService { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Operation { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        [Column(TypeName = "jsonb")]
        public string RequestPayload { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ResponsePayload { get; set; } = "{}";

        [MaxLength(512)]
        public string ErrorMessage { get; set; } = string.Empty;

        [MaxLength(64)]
        public string Platform { get; set; } = string.Empty;

        public int RetryCount { get; set; }

        public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? CompletedAt { get; set; }

        [ForeignKey("ApplicationId")]
        public PartnerApplicationEntity? Application { get; set; }
    }

    [Table("partner_orchestration_steps")]
    public class PartnerOrchestrationStepEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string WorkflowId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string StepName { get; set; } = string.Empty;

        public int StepOrder { get; set; }

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        [MaxLength(256)]
        public string ExecutedBy { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string StepData { get; set; } = "{}";

        [MaxLength(512)]
        public string ErrorMessage { get; set; } = string.Empty;

        [MaxLength(64)]
        public string Platform { get; set; } = string.Empty;

        public DateTime? StartedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("ApplicationId")]
        public PartnerApplicationEntity? Application { get; set; }
    }

    [Table("partner_monitoring_events")]
    public class PartnerMonitoringEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Severity { get; set; } = "info";

        [Required]
        [MaxLength(512)]
        public string Message { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string MetricsData { get; set; } = "{}";

        [MaxLength(128)]
        public string Source { get; set; } = string.Empty;

        [MaxLength(64)]
        public string Platform { get; set; } = string.Empty;

        public bool AlertSent { get; set; }

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    }

    [Table("partner_validation_gates")]
    public class PartnerValidationGateEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string GateName { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Result { get; set; } = "pending";

        [Column(TypeName = "jsonb")]
        public string CheckResults { get; set; } = "{}";

        public int TotalChecks { get; set; }

        public int PassedChecks { get; set; }

        public int FailedChecks { get; set; }

        [MaxLength(256)]
        public string ExecutedBy { get; set; } = string.Empty;

        [MaxLength(64)]
        public string Platform { get; set; } = string.Empty;

        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("ApplicationId")]
        public PartnerApplicationEntity? Application { get; set; }
    }
}
