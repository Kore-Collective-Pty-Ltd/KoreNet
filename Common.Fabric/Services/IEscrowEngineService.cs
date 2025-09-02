using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IEscrowEngineService
    {
        Task<EscrowCreationResult> CreateEscrowAsync(EscrowCreationRequest request);
        Task<EscrowReleaseResult> ReleaseEscrowAsync(EscrowReleaseRequest request);
        Task<EscrowConditionResult> EvaluateConditionsAsync(string escrowId);
        Task<EscrowStatus> GetEscrowStatusAsync(string escrowId);
        Task<List<EscrowSummary>> GetActiveEscrowsAsync(string vaultId);
        Task<bool> UpdateEscrowConditionsAsync(string escrowId, List<EscrowCondition> conditions);
        Task<OracleIntegrationResult> IntegrateOracleDataAsync(string escrowId, string oracleDataId);
    }

    public class EscrowCreationRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string CounterpartyId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public List<EscrowCondition> ReleaseConditions { get; set; } = new();
        public DateTime ExpiryDate { get; set; }
        public string Purpose { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class EscrowCreationResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public List<string> ConditionIds { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class EscrowReleaseRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string ReleaseType { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
        public Dictionary<string, object> ReleaseData { get; set; } = new();
    }

    public class EscrowReleaseResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal ReleasedAmount { get; set; }
        public string ReleaseType { get; set; } = string.Empty;
        public DateTime ReleasedAt { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class EscrowConditionResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public bool AllConditionsMet { get; set; }
        public List<ConditionEvaluation> ConditionResults { get; set; } = new();
        public DateTime EvaluatedAt { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
    }

    public class EscrowStatus
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? ExpiryDate { get; set; }
        public List<EscrowCondition> Conditions { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class EscrowSummary
    {
        public string EscrowId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public int PendingConditions { get; set; }
        public string Purpose { get; set; } = string.Empty;
    }

    public class EscrowCondition
    {
        public string ConditionId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string OracleDataSource { get; set; } = string.Empty;
        public bool IsRequired { get; set; } = true;
        public DateTime? Deadline { get; set; }
    }

    public class ConditionEvaluation
    {
        public string ConditionId { get; set; } = string.Empty;
        public bool IsMet { get; set; }
        public string Result { get; set; } = string.Empty;
        public DateTime EvaluatedAt { get; set; }
        public Dictionary<string, object> EvaluationData { get; set; } = new();
        public string OracleResponse { get; set; } = string.Empty;
    }

    public class OracleIntegrationResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public string OracleDataId { get; set; } = string.Empty;
        public bool IntegrationSuccess { get; set; }
        public DateTime IntegratedAt { get; set; }
        public Dictionary<string, object> OracleData { get; set; } = new();
        public List<string> Errors { get; set; } = new();
    }
}
