using System;
using Common.Fabric.Models;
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
