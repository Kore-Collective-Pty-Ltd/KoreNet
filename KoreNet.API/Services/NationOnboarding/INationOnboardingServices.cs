using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using KoreNet.API.Models.NationOnboarding;

namespace KoreNet.API.Services.NationOnboarding
{
    public interface INationVerificationEngine
    {
        Task<NationVerificationResult> VerifyCountryApplicationAsync(string applicationId);
        Task<NationVerificationResult> VerifyKingdomApplicationAsync(string applicationId);
        Task<NationVerificationResult> VerifyDomainOwnershipAsync(string domain);
        Task<NationVerificationResult> VerifyEmailDomainAsync(string email, string officialDomain);
        Task<NationVerificationResult> VerifyCertificateChainAsync(string certificateData, string issuerType);
        Task<NationVerificationResult> ScreenSanctionsAsync(string nationName, string jurisdiction);
        Task<NationVerificationResult> DetectDuplicateNationAsync(string legalName, string jurisdiction);
        Task<NationVerificationResult> VerifyAuthorityDocumentsAsync(string applicationId, string entityType);
        Task<int> CalculateRiskScoreAsync(string applicationId, string entityType);
    }

    public class NationVerificationResult
    {
        public string OverallResult { get; set; } = "pending";
        public int RiskScore { get; set; }
        public List<NationVerificationCheckResult> Checks { get; set; } = new();
    }

    public class NationVerificationCheckResult
    {
        public string CheckName { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    public interface INationSecureUploadService
    {
        Task<NationUploadResult> UploadDocumentAsync(
            string applicationId, string entityType, string fileName,
            string contentType, Stream fileStream, long fileSize);
        Task<bool> ValidateMimeTypeAsync(string contentType, Stream fileStream);
        Task<string> ScanForVirusesAsync(Stream fileStream, string fileName);
        Task<string> GenerateSignedUrlAsync(string documentId, int expiryMinutes = 60);
    }

    public class NationUploadResult
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string FileHash { get; set; } = string.Empty;
        public string BlobStoragePath { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public interface INationOnboardingSecurityService
    {
        bool ValidateTimestampWindow(long timestamp, int windowSeconds = 300);
        Task<bool> ValidateSignatureAsync(string payload, string signature, string timestamp);
        Task<bool> CheckIdempotencyAsync(string idempotencyKey);
        Task RecordIdempotencyAsync(string idempotencyKey, string applicationId);
        string ComputeAuditHash(string data);
        Task<bool> ValidateDevicePostureAsync(string deviceInfo);
        Task<bool> DetectGeoVelocityAnomalyAsync(string userId, string currentIp);
        Task<bool> RequiresStepUpAuthAsync(string action, int riskScore);
    }

    public interface INationOnboardingTelemetryService
    {
        void RecordSubmission(string applicationId, string entityType, string jurisdiction);
        void RecordValidationResult(string applicationId, string result, int riskScore);
        void RecordUpload(string applicationId, string contentType, long fileSize);
        void RecordStateTransition(string applicationId, string fromState, string toState);
        void RecordReview(string applicationId, string reviewerId, string action);
        void RecordProvisioningEvent(string tenantId, string eventType);
        void RecordSecurityEvent(string tenantId, string eventType, string severity);
        void RecordComplianceCheck(string tenantId, string policyPack, string result);
        Task<object> GetMetricsAsync();
    }

    public interface INationProvisioningOrchestrator
    {
        Task<NationProvisioningResponse> ProvisionCountryTenantAsync(string applicationId);
        Task<NationProvisioningResponse> ProvisionKingdomTenantAsync(string applicationId);
        Task<bool> CreateTenantDomainsAsync(string tenantId, string shortName);
        Task<bool> RegisterInDirectoryAsync(string tenantId);
        Task<bool> DeactivateTenantAsync(string tenantId, string reason);
    }

    public interface INationIamService
    {
        Task<List<string>> ProvisionCountryRolesAsync(string tenantId);
        Task<List<string>> ProvisionKingdomRolesAsync(string tenantId);
        Task<bool> AssignRoleAsync(string tenantId, string userId, string roleId);
        Task<bool> RevokeRoleAsync(string tenantId, string userId, string roleId);
        Task<bool> ValidateSegregationOfDutiesAsync(string tenantId, string userId, string action);
        Task<bool> ValidateDualControlAsync(string tenantId, string action, string governmentApproverId, string royalApproverId);
    }

    public interface INationCredentialService
    {
        Task<List<string>> IssueCredentialsAsync(string tenantId, string entityType, int jwtValidityDays, bool mtlsEnabled);
        Task<bool> RotateCredentialAsync(string credentialId);
        Task<bool> RevokeCredentialAsync(string credentialId, string reason);
        Task<string> IssueSovereignSigningKeyAsync(string tenantId, string trustRoot);
    }

    public interface INationModuleService
    {
        Task<bool> EnableModuleAsync(string tenantId, string moduleName);
        Task<bool> DisableModuleAsync(string tenantId, string moduleName);
        Task<bool> ActivateKillSwitchAsync(string tenantId, string moduleName);
        Task<bool> RollbackModuleAsync(string tenantId, string moduleName);
        Task<List<string>> GetAvailableModulesAsync();
    }

    public interface INationReportingService
    {
        Task<NationComplianceReport> GenerateComplianceReportAsync(string tenantId, string reportType);
        Task<string> CreateSubscriptionAsync(NationReportSubscriptionRequest request);
        Task<bool> CancelSubscriptionAsync(string subscriptionId);
        Task<SovereignSecurityPolicyStatus> GetSspStatusAsync(string tenantId);
        Task<SovereignGovernancePolicyStatus> GetSgcpStatusAsync(string tenantId);
        Task<NationMonitoringStatus> GetMonitoringStatusAsync(string tenantId);
    }

    public interface INationWorkflowOrchestrator
    {
        Task<NationWorkflowStatusResponse> GetWorkflowStatusAsync(string applicationId, string entityType);
        Task<bool> ExecuteIntakeWorkflowAsync(string applicationId, string entityType);
        Task<bool> ExecuteValidationWorkflowAsync(string applicationId, string entityType);
        Task<bool> ExecuteApprovalWorkflowAsync(string applicationId, string entityType);
        Task<bool> ExecuteProvisioningWorkflowAsync(string applicationId, string entityType);
        Task<bool> ExecuteActivationWorkflowAsync(string applicationId, string entityType);
        Task<bool> ExecuteModuleLifecycleAsync(string tenantId, string moduleName, string action);
        Task<bool> ExecuteCredentialLifecycleAsync(string credentialId, string action);
        Task<bool> ExecuteIncidentEscalationAsync(string tenantId, string incidentId);
    }

    public interface INationSovereignPolicyEngine
    {
        Task<bool> EnforceZeroTrustAsync(string tenantId, string action, string actorId, string deviceInfo);
        Task<bool> ValidateDevicePostureAsync(string deviceInfo);
        Task<bool> DetectGeoVelocityAsync(string actorId, string currentLocation, string previousLocation);
        Task<bool> RequiresStepUpAuthAsync(string tenantId, string action, int currentRiskLevel);
        Task<bool> DetectAnomalyAsync(string tenantId, string actionPattern);
        Task<bool> AutoSuspendOnAnomalyAsync(string tenantId, string reason);
        Task<bool> EnforceKeyRotationAsync(string tenantId);
        Task<bool> LogImmutableAuditAsync(string tenantId, string action, string actor, string detail);
        Task<bool> EnforceDualControlAsync(string tenantId, string action, string governmentApprover, string royalApprover);
        Task<bool> GenerateEvidenceAsync(string tenantId, string action, string who, string what, string why);
    }
}
