using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models.BankOnboarding
{
    public class LickSignatureRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string LickVariant { get; set; } = string.Empty;

        [Required]
        public string Data { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AuthorizedBy { get; set; } = string.Empty;
    }

    public class LickBatchSignatureRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        public string[] LickVariants { get; set; } = Array.Empty<string>();

        [Required]
        public string Data { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AuthorizedBy { get; set; } = string.Empty;
    }

    public class LickAllVariantsRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        public string Data { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AuthorizedBy { get; set; } = string.Empty;
    }

    public class EnhancedLickVerifyRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string LickVariant { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AuthorizedBy { get; set; } = string.Empty;
    }

    public class LickLifecycleRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string OperationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Action { get; set; } = string.Empty;
    }

    public class UvRunAllRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;
    }

    public class UvRunSingleRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string UvVariant { get; set; } = string.Empty;
    }

    public class CrossIntegrationRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;
    }

    public class OrchestrationInitRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string TriggeredBy { get; set; } = string.Empty;
    }

    public class OrchestrationAdvanceRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string WorkflowId { get; set; } = string.Empty;
    }

    public class OrchestrationStepRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string WorkflowId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string StepName { get; set; } = string.Empty;
    }

    public class ValidationGateRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;
    }

    public class LickSignatureDto
    {
        public long Id { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string KeyDomain { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime? ValidatedAt { get; set; }
        public DateTime? ExpiredAt { get; set; }
    }

    public class UvCheckDto
    {
        public long Id { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string UvVariant { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public decimal RiskContribution { get; set; }
        public string DataSource { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
    }

    public class CrossIntegrationEventDto
    {
        public long Id { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string TargetService { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class OrchestrationStepDto
    {
        public string StepName { get; set; } = string.Empty;
        public int StepOrder { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class EnhancedPortalStatusResponse
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public LickStatusSummary LickStatus { get; set; } = new();
        public UvStatusSummary UvStatus { get; set; } = new();
        public CrossIntegrationStatusSummary CrossIntegrationStatus { get; set; } = new();
        public OrchestrationStatusSummary OrchestrationStatus { get; set; } = new();
        public MonitoringStatusSummary MonitoringStatus { get; set; } = new();
    }

    public class LickStatusSummary
    {
        public int TotalSignatures { get; set; }
        public int ActiveSignatures { get; set; }
        public int ExpiredSignatures { get; set; }
        public int RevokedSignatures { get; set; }
        public string[] VariantsCovered { get; set; } = Array.Empty<string>();
    }

    public class UvStatusSummary
    {
        public int TotalChecks { get; set; }
        public int PassedChecks { get; set; }
        public int FailedChecks { get; set; }
        public int PendingChecks { get; set; }
        public decimal AggregateRiskScore { get; set; }
        public string OverallResult { get; set; } = string.Empty;
    }

    public class CrossIntegrationStatusSummary
    {
        public int TotalIntegrations { get; set; }
        public int CompletedIntegrations { get; set; }
        public int FailedIntegrations { get; set; }
        public string[] IntegratedServices { get; set; } = Array.Empty<string>();
    }

    public class OrchestrationStatusSummary
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string CurrentStep { get; set; } = string.Empty;
        public string OverallStatus { get; set; } = string.Empty;
        public int TotalSteps { get; set; }
        public int CompletedSteps { get; set; }
        public decimal ProgressPercent { get; set; }
    }

    public class MonitoringStatusSummary
    {
        public int EventCount { get; set; }
        public int AlertCount { get; set; }
        public string PipelineHealth { get; set; } = string.Empty;
        public bool ValidationGatePassed { get; set; }
    }
}
