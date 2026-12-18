using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models.NationOnboarding
{
    public enum NationEntityType
    {
        Country,
        Kingdom
    }

    public enum NationApplicationState
    {
        Draft,
        Submitted,
        UnderReview,
        Validated,
        Provisioning,
        Activated,
        Rejected
    }

    public enum MonarchyType
    {
        Constitutional,
        Absolute
    }

    public enum ConstitutionalModel
    {
        Federal,
        Unitary
    }

    public enum RoyalSigningAuthority
    {
        Single,
        Dual
    }

    public static class NationApplicationStates
    {
        public const string Draft = "draft";
        public const string Submitted = "submitted";
        public const string UnderReview = "under_review";
        public const string Validated = "validated";
        public const string Provisioning = "provisioning";
        public const string Activated = "activated";
        public const string Rejected = "rejected";

        public static readonly string[] ValidTransitions_Draft = new[] { Submitted };
        public static readonly string[] ValidTransitions_Submitted = new[] { UnderReview, Rejected };
        public static readonly string[] ValidTransitions_UnderReview = new[] { Validated, Rejected };
        public static readonly string[] ValidTransitions_Validated = new[] { Provisioning, Rejected };
        public static readonly string[] ValidTransitions_Provisioning = new[] { Activated, Rejected };

        public static bool IsValidTransition(string from, string to)
        {
            return from switch
            {
                Draft => Array.Exists(ValidTransitions_Draft, s => s == to),
                Submitted => Array.Exists(ValidTransitions_Submitted, s => s == to),
                UnderReview => Array.Exists(ValidTransitions_UnderReview, s => s == to),
                Validated => Array.Exists(ValidTransitions_Validated, s => s == to),
                Provisioning => Array.Exists(ValidTransitions_Provisioning, s => s == to),
                _ => false
            };
        }
    }

    public class CountryApplicationRequest
    {
        [Required]
        public string LegalName { get; set; } = string.Empty;

        [Required]
        public string ShortName { get; set; } = string.Empty;

        [Required]
        public string Jurisdiction { get; set; } = string.Empty;

        [Required]
        public string Capital { get; set; } = string.Empty;

        [Required]
        public string OfficialGovDomain { get; set; } = string.Empty;

        [Required]
        public string OfficialFinanceDomain { get; set; } = string.Empty;

        [Required]
        public string CentralBankDomain { get; set; } = string.Empty;

        [Required]
        public ContactMatrix ContactMatrix { get; set; } = new();

        public List<string> RequestedCapabilities { get; set; } = new();

        public List<string> IpRanges { get; set; } = new();

        [Required]
        public List<MinistryInfo> Ministries { get; set; } = new();

        [Required]
        public string ConstitutionalModel { get; set; } = "federal";

        public string? ElectionsAuthority { get; set; }

        public string SubmittedByEmail { get; set; } = string.Empty;

        public string SubmittedByName { get; set; } = string.Empty;

        public string? IdempotencyKey { get; set; }

        public long Timestamp { get; set; }

        public string? Signature { get; set; }
    }

    public class KingdomApplicationRequest
    {
        [Required]
        public string LegalName { get; set; } = string.Empty;

        [Required]
        public string ShortName { get; set; } = string.Empty;

        [Required]
        public string Jurisdiction { get; set; } = string.Empty;

        [Required]
        public string Capital { get; set; } = string.Empty;

        [Required]
        public string OfficialGovDomain { get; set; } = string.Empty;

        [Required]
        public string OfficialFinanceDomain { get; set; } = string.Empty;

        [Required]
        public string CentralBankDomain { get; set; } = string.Empty;

        [Required]
        public ContactMatrix ContactMatrix { get; set; } = new();

        public List<string> RequestedCapabilities { get; set; } = new();

        public List<string> IpRanges { get; set; } = new();

        [Required]
        public string MonarchyType { get; set; } = "constitutional";

        [Required]
        public List<RoyalOfficeInfo> RoyalOffices { get; set; } = new();

        [Required]
        public string RoyalSigningAuthority { get; set; } = "dual";

        public string? RoyalTreasuryContact { get; set; }

        public string? CourtOpsContact { get; set; }

        public string? RoyalAuditContact { get; set; }

        public bool DualControlRequired { get; set; } = true;

        public bool RoyalCaRequired { get; set; }

        public string SubmittedByEmail { get; set; } = string.Empty;

        public string SubmittedByName { get; set; } = string.Empty;

        public string? IdempotencyKey { get; set; }

        public long Timestamp { get; set; }

        public string? Signature { get; set; }
    }

    public class ContactMatrix
    {
        [Required]
        public string OpsEmail { get; set; } = string.Empty;

        [Required]
        public string TreasuryOpsEmail { get; set; } = string.Empty;

        [Required]
        public string EscalationEmail { get; set; } = string.Empty;

        [Required]
        public string ManagementEmail { get; set; } = string.Empty;
    }

    public class MinistryInfo
    {
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string ContactEmail { get; set; } = string.Empty;
        public string Domain { get; set; } = string.Empty;
    }

    public class RoyalOfficeInfo
    {
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string ContactEmail { get; set; } = string.Empty;
        public string SignatoryName { get; set; } = string.Empty;
        public string SignatoryTitle { get; set; } = string.Empty;
    }

    public class NationApplicationResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string TrackingToken { get; set; } = string.Empty;
        public string TrackingUrl { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public NationValidationSummary? ValidationSummary { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class NationApplicationStatusResponse
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string LegalName { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string ValidationStatus { get; set; } = string.Empty;
        public int RiskScore { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ReviewedAt { get; set; }
    }

    public class NationValidationSummary
    {
        public string OverallResult { get; set; } = string.Empty;
        public int RiskScore { get; set; }
        public NationValidationCheck[] Checks { get; set; } = Array.Empty<NationValidationCheck>();
    }

    public class NationValidationCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    public class NationDocumentUploadResponse
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class NationVerificationResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string LegalName { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string ValidationStatus { get; set; } = string.Empty;
        public int RiskScore { get; set; }
        public bool IsValid { get; set; }
        public string AuditHash { get; set; } = string.Empty;
        public NationVerificationDetail[] VerificationDetails { get; set; } = Array.Empty<NationVerificationDetail>();
    }

    public class NationVerificationDetail
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Detail { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
    }

    public class NationAdminReviewRequest
    {
        [Required]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        public string EntityType { get; set; } = string.Empty;

        [Required]
        public string Action { get; set; } = string.Empty;

        public string? ReviewNotes { get; set; }

        public string? RejectionReason { get; set; }

        [Required]
        public string ReviewerId { get; set; } = string.Empty;

        [Required]
        public string ReviewerTeam { get; set; } = string.Empty;

        public string? ApprovalSignature { get; set; }
    }

    public class NationAdminReviewResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string NewState { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class NationAdminQueueResponse
    {
        public string QueueType { get; set; } = string.Empty;
        public int TotalCount { get; set; }
        public int PendingReview { get; set; }
        public int HighRisk { get; set; }
        public List<NationAdminQueueItem> Items { get; set; } = new();
    }

    public class NationAdminQueueItem
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string LegalName { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public int RiskScore { get; set; }
        public string ValidationStatus { get; set; } = string.Empty;
        public string? ReviewerId { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    public class NationProvisioningRequest
    {
        [Required]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        public string EntityType { get; set; } = string.Empty;

        public List<string> EnabledModules { get; set; } = new();

        public int JwtValidityDays { get; set; } = 7;

        public bool MtlsEnabled { get; set; } = true;
    }

    public class NationProvisioningResponse
    {
        public bool Success { get; set; }
        public string TenantId { get; set; } = string.Empty;
        public string PortalDomain { get; set; } = string.Empty;
        public string AdminPortalDomain { get; set; } = string.Empty;
        public string OnboardingSiteUrl { get; set; } = string.Empty;
        public List<string> IssuedCredentials { get; set; } = new();
        public List<string> AssignedRoles { get; set; } = new();
        public List<string> EnabledModules { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class NationModuleToggleRequest
    {
        [Required]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        public string ModuleName { get; set; } = string.Empty;

        [Required]
        public string Action { get; set; } = string.Empty;
    }

    public class NationReportSubscriptionRequest
    {
        [Required]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        public string ReportType { get; set; } = string.Empty;

        [Required]
        public string DeliveryMethod { get; set; } = "email";

        public string ScheduleCron { get; set; } = string.Empty;

        public List<string> Recipients { get; set; } = new();

        public Dictionary<string, string>? ThresholdConfig { get; set; }
    }

    public class SovereignSecurityPolicyStatus
    {
        public string TenantId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public bool ZeroTrustEnabled { get; set; }
        public bool DevicePostureValidation { get; set; }
        public bool GeoVelocityDetection { get; set; }
        public bool StepUpAuthOnRisk { get; set; }
        public bool AnomalyDetectionActive { get; set; }
        public bool KeyRotationCompliant { get; set; }
        public bool ImmutableAuditLogsActive { get; set; }
        public int AuditRetentionYears { get; set; } = 7;
        public string OverallStatus { get; set; } = "compliant";
        public DateTime LastAssessedAt { get; set; }
    }

    public class SovereignGovernancePolicyStatus
    {
        public string TenantId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public bool ApprovalWorkflowsActive { get; set; }
        public bool SegregationOfDutiesEnforced { get; set; }
        public bool ChangeControlActive { get; set; }
        public bool DualControlDefaultsForKingdom { get; set; }
        public bool EvidenceGenerationActive { get; set; }
        public int PendingApprovals { get; set; }
        public int CompletedApprovals { get; set; }
        public string OverallStatus { get; set; } = "compliant";
        public DateTime LastAssessedAt { get; set; }
    }

    public class NationWorkflowStatusResponse
    {
        public string TenantId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public List<WorkflowStepStatus> Steps { get; set; } = new();
        public string CurrentStep { get; set; } = string.Empty;
        public string OverallStatus { get; set; } = string.Empty;
    }

    public class WorkflowStepStatus
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? CompletedBy { get; set; }
    }

    public class NationMonitoringStatus
    {
        public string TenantId { get; set; } = string.Empty;
        public double AvailabilitySlo { get; set; }
        public double LatencySlo { get; set; }
        public double ErrorRateSlo { get; set; }
        public int IdentityAnomalies { get; set; }
        public int ConfigDriftDetections { get; set; }
        public int IntegrationHealthScore { get; set; }
        public DateTime LastCheckedAt { get; set; }
    }

    public class NationComplianceReport
    {
        public string TenantId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public SovereignSecurityPolicyStatus? SspStatus { get; set; }
        public SovereignGovernancePolicyStatus? SgcpStatus { get; set; }
        public List<NationComplianceEvidenceItem> Evidence { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class NationComplianceEvidenceItem
    {
        public string EvidenceId { get; set; } = string.Empty;
        public string PolicyPack { get; set; } = string.Empty;
        public string Who { get; set; } = string.Empty;
        public string What { get; set; } = string.Empty;
        public string Why { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public DateTime GeneratedAt { get; set; }
    }
}
