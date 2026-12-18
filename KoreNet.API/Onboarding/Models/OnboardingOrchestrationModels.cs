using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using Fabric.Data.Entities.UnifiedOnboarding;

namespace KoreNet.API.Onboarding.Models
{
    public class CreateOnboardingCaseRequest
    {
        [Required]
        public OnboardingEntityType EntityType { get; set; }

        [Required]
        public List<OnboardingTargetPlatform> TargetPlatforms { get; set; } = new();

        [Required]
        [MaxLength(256)]
        public string EntityName { get; set; } = string.Empty;

        [MaxLength(64)]
        public string EntityClass { get; set; } = string.Empty;

        [MaxLength(128)]
        public string JurisdictionCountry { get; set; } = string.Empty;

        [MaxLength(128)]
        public string RegistrationNumber { get; set; } = string.Empty;

        [MaxLength(256)]
        public string DomainName { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Website { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string ContactEmail { get; set; } = string.Empty;

        public Dictionary<string, object> Payload { get; set; } = new();

        [MaxLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        public long Timestamp { get; set; }
    }

    public class SubmitCaseRequest
    {
        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        public long Timestamp { get; set; }
    }

    public class ApproveCaseRequest
    {
        [Required]
        [MaxLength(32)]
        public string Decision { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string Reason { get; set; } = string.Empty;

        public List<string> Conditions { get; set; } = new();

        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;
    }

    public class NegotiateCaseRequest
    {
        public List<string> RequestedCapabilities { get; set; } = new();

        public Dictionary<string, object> ConstraintOverrides { get; set; } = new();

        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;
    }

    public class ProvisionCaseRequest
    {
        public Dictionary<string, object> ProvisioningOverrides { get; set; } = new();

        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;
    }

    public class RollbackCaseRequest
    {
        [Required]
        [MaxLength(1024)]
        public string Reason { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;
    }

    public class OnboardingCaseResponse
    {
        public bool Success { get; set; }
        public string CaseId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public List<string> TargetPlatforms { get; set; } = new();
        public string State { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public string RiskTier { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string TrackingUrl { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ApprovedAt { get; set; }
        public DateTime? ActivatedAt { get; set; }
    }

    public class OnboardingCaseStatusResponse
    {
        public bool Success { get; set; }
        public string CaseId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public string RiskTier { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public List<StateEventDto> StateHistory { get; set; } = new();
        public List<TaskStatusDto> Tasks { get; set; } = new();
        public List<ApprovalDto> Approvals { get; set; } = new();
        public NegotiationSummaryDto? NegotiationSummary { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    public class StateEventDto
    {
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public DateTime TransitionedAt { get; set; }
    }

    public class TaskStatusDto
    {
        public string TaskId { get; set; } = string.Empty;
        public string StepName { get; set; } = string.Empty;
        public int StepOrder { get; set; }
        public string Status { get; set; } = string.Empty;
        public int RetryCount { get; set; }
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class ApprovalDto
    {
        public string ApprovalType { get; set; } = string.Empty;
        public string Approver { get; set; } = string.Empty;
        public string Decision { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public DateTime DecidedAt { get; set; }
    }

    public class NegotiationSummaryDto
    {
        public List<string> AcceptedCapabilities { get; set; } = new();
        public List<CapabilityDenialDto> DeniedCapabilities { get; set; } = new();
        public List<string> RequiredUpgrades { get; set; } = new();
        public string ContractVersion { get; set; } = string.Empty;
        public bool IsSigned { get; set; }
    }

    public class CapabilityDenialDto
    {
        public string Capability { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class OnboardingApproveResponse
    {
        public bool Success { get; set; }
        public string CaseId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string Decision { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class OnboardingNegotiateResponse
    {
        public bool Success { get; set; }
        public string CaseId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public NegotiationSummaryDto? NegotiationResult { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class OnboardingProvisionResponse
    {
        public bool Success { get; set; }
        public string CaseId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public List<TaskStatusDto> ProvisioningTasks { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class OnboardingRollbackResponse
    {
        public bool Success { get; set; }
        public string CaseId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public List<TaskStatusDto> CompensationTasks { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class IntakeApplicationRequest
    {
        [Required]
        [MaxLength(256)]
        public string EntityName { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string ContactEmail { get; set; } = string.Empty;

        [MaxLength(128)]
        public string JurisdictionCountry { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Website { get; set; } = string.Empty;

        public Dictionary<string, object> ApplicationData { get; set; } = new();

        [MaxLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        public long Timestamp { get; set; }
    }

    public class IntakeApplicationResponse
    {
        public bool Success { get; set; }
        public string CaseId { get; set; } = string.Empty;
        public string TrackingUrl { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }
}
