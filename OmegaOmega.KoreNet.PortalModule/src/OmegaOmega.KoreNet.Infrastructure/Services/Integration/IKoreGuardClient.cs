using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IKoreGuardClient
    {
        Task<GuardDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<List<SecurityPolicy>> GetPoliciesAsync(CancellationToken ct = default);
        Task<SecurityPolicy> GetPolicyAsync(string policyId, CancellationToken ct = default);
        Task<PolicyResult> CreatePolicyAsync(CreatePolicyRequest request, CancellationToken ct = default);
        Task<PolicyResult> UpdatePolicyAsync(string policyId, UpdatePolicyRequest request, CancellationToken ct = default);
        Task<PolicyResult> DeletePolicyAsync(string policyId, CancellationToken ct = default);
        Task<AccessValidationResult> ValidateAccessAsync(AccessValidationRequest request, CancellationToken ct = default);
        Task<List<SecurityEvent>> GetSecurityEventsAsync(SecurityEventQuery query, CancellationToken ct = default);
        Task<ThreatAssessment> GetThreatAssessmentAsync(string entityId, CancellationToken ct = default);
        Task<List<AuditLogEntry>> GetAuditLogsAsync(AuditLogQuery query, CancellationToken ct = default);
        Task<MultiSignatureConfig> GetMultiSignatureConfigAsync(string vaultId, CancellationToken ct = default);
        Task<MultiSignatureResult> UpdateMultiSignatureConfigAsync(string vaultId, MultiSignatureConfig config, CancellationToken ct = default);
    }

    public class GuardDashboard
    {
        public int TotalPolicies { get; set; }
        public int ActivePolicies { get; set; }
        public int SecurityEventsToday { get; set; }
        public int BlockedAccessAttempts { get; set; }
        public double ThreatLevel { get; set; }
        public List<SecurityEvent> RecentEvents { get; set; } = new();
        public List<SecurityPolicy> ActivePolicies_ { get; set; } = new();
        public SecurityMetrics Metrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class SecurityMetrics
    {
        public int TotalAccessRequests { get; set; }
        public int ApprovedRequests { get; set; }
        public int DeniedRequests { get; set; }
        public double ApprovalRate { get; set; }
        public int HighRiskEvents { get; set; }
        public int MediumRiskEvents { get; set; }
        public int LowRiskEvents { get; set; }
    }

    public class SecurityPolicy
    {
        public string PolicyId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string PolicyType { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public List<PolicyRule> Rules { get; set; } = new();
        public List<string> ApplicableRoles { get; set; } = new();
        public List<string> ApplicableResources { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
    }

    public class PolicyRule
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleType { get; set; } = string.Empty;
        public string Condition { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public int Priority { get; set; }
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class CreatePolicyRequest
    {
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string PolicyType { get; set; } = string.Empty;
        public List<PolicyRule> Rules { get; set; } = new();
        public List<string> ApplicableRoles { get; set; } = new();
        public List<string> ApplicableResources { get; set; } = new();
        public string CreatedBy { get; set; } = string.Empty;
    }

    public class UpdatePolicyRequest
    {
        public string? Name { get; set; }
        public string? Description { get; set; }
        public bool? IsActive { get; set; }
        public List<PolicyRule>? Rules { get; set; }
        public List<string>? ApplicableRoles { get; set; }
        public List<string>? ApplicableResources { get; set; }
    }

    public class PolicyResult
    {
        public bool Success { get; set; }
        public string PolicyId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AccessValidationRequest
    {
        public string UserId { get; set; } = string.Empty;
        public string Resource { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public Dictionary<string, object> Context { get; set; } = new();
    }

    public class AccessValidationResult
    {
        public bool IsAllowed { get; set; }
        public string Decision { get; set; } = string.Empty;
        public string PolicyId { get; set; } = string.Empty;
        public string RuleId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
    }

    public class SecurityEventQuery
    {
        public string EventType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class SecurityEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string Resource { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Outcome { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

    public class ThreatAssessment
    {
        public string EntityId { get; set; } = string.Empty;
        public double ThreatScore { get; set; }
        public string ThreatLevel { get; set; } = string.Empty;
        public List<ThreatIndicator> Indicators { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
        public DateTime AssessedAt { get; set; }
    }

    public class ThreatIndicator
    {
        public string IndicatorType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double Score { get; set; }
        public string Severity { get; set; } = string.Empty;
    }

    public class AuditLogQuery
    {
        public string UserId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Resource { get; set; } = string.Empty;
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class AuditLogEntry
    {
        public string LogId { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Resource { get; set; } = string.Empty;
        public string Outcome { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

    public class MultiSignatureConfig
    {
        public string VaultId { get; set; } = string.Empty;
        public int RequiredSignatures { get; set; }
        public List<AuthorizedSigner> AuthorizedSigners { get; set; } = new();
        public List<SignatureThreshold> Thresholds { get; set; } = new();
        public bool IsActive { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    public class AuthorizedSigner
    {
        public string SignerId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime AddedAt { get; set; }
    }

    public class SignatureThreshold
    {
        public decimal MinAmount { get; set; }
        public decimal MaxAmount { get; set; }
        public int RequiredSignatures { get; set; }
    }

    public class MultiSignatureResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
