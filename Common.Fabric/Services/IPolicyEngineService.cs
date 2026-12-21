using System.Threading.Tasks;
using System.Collections.Generic;

namespace Common.Fabric.Services
{
    public interface IPolicyEngineService
    {
        Task<PolicyValidationResult> ValidateTransferAsync(TransferPolicyRequest request);
        Task<PolicyValidationResult> ValidateVaultOperationAsync(VaultPolicyRequest request);
        Task<ComplianceResult> CheckComplianceAsync(ComplianceRequest request);
        Task<RiskAssessmentResult> AssessRiskAsync(RiskAssessmentRequest request);
        Task<List<PolicyRule>> GetActivePoliciesAsync(string policyType);
        Task<bool> UpdatePolicyAsync(PolicyRule policy);
    }

    public class TransferPolicyRequest
    {
        public string FromVaultId { get; set; } = string.Empty;
        public string ToVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransferType { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class VaultPolicyRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class ComplianceRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CounterpartyType { get; set; } = string.Empty;
        public Dictionary<string, string> KycData { get; set; } = new();
    }

    public class RiskAssessmentRequest
    {
        public string UserId { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Destination { get; set; } = string.Empty;
        public Dictionary<string, object> Context { get; set; } = new();
    }

    public class PolicyValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> Violations { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
        public string PolicyVersion { get; set; } = string.Empty;
        public Dictionary<string, object> AdditionalData { get; set; } = new();
    }

    public class ComplianceResult
    {
        public bool IsCompliant { get; set; }
        public List<string> RequiredActions { get; set; } = new();
        public string ComplianceLevel { get; set; } = string.Empty;
        public Dictionary<string, string> RegulationStatus { get; set; } = new();
    }

    public class RiskAssessmentResult
    {
        public string RiskLevel { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public List<string> RiskFactors { get; set; } = new();
        public bool RequiresApproval { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
    }

    public class PolicyRule
    {
        public string Id { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Condition { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public int Priority { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public Dictionary<string, object> Parameters { get; set; } = new();
    }
}
