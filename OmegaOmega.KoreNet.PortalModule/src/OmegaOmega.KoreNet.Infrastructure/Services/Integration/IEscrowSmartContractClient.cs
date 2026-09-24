using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IEscrowSmartContractClient
    {
        Task<EscrowContractResult> CreateEscrowContractAsync(CreateEscrowContractRequest request, CancellationToken ct = default);
        Task<EscrowContractResult> FundEscrowAsync(string escrowId, FundEscrowRequest request, CancellationToken ct = default);
        Task<ConditionVerificationResult> VerifyConditionAsync(string escrowId, string conditionId, CancellationToken ct = default);
        Task<ComplianceVerificationResult> VerifyComplianceAsync(string escrowId, CancellationToken ct = default);
        Task<EscrowContractResult> ReleaseEscrowAsync(string escrowId, ReleaseEscrowRequest request, CancellationToken ct = default);
        Task<EscrowContractResult> RefundEscrowAsync(string escrowId, RefundEscrowRequest request, CancellationToken ct = default);
        Task<EscrowContractDetails> GetEscrowDetailsAsync(string escrowId, CancellationToken ct = default);
        Task<List<EscrowContractDetails>> ListEscrowsAsync(EscrowListFilter? filter = null, CancellationToken ct = default);
        Task<EscrowStatistics> GetSystemStatisticsAsync(CancellationToken ct = default);
        Task<BlockchainAnchorResult> AnchorToBlockchainAsync(string escrowId, CancellationToken ct = default);
        Task<List<EscrowAuditEntry>> GetAuditTrailAsync(string escrowId, CancellationToken ct = default);
    }

    public class CreateEscrowContractRequest
    {
        public string DepositorId { get; set; } = string.Empty;
        public string BeneficiaryId { get; set; } = string.Empty;
        public string AgentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Chain { get; set; } = "ethereum";
        public List<EscrowConditionDefinition> Conditions { get; set; } = new();
        public string Purpose { get; set; } = string.Empty;
        public DateTime? ExpirationDate { get; set; }
        public int RequiredSignatures { get; set; } = 2;
        public List<string> AuthorizedSigners { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class EscrowConditionDefinition
    {
        public string ConditionType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string OracleEndpoint { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class FundEscrowRequest
    {
        public string FunderId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceWallet { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
    }

    public class ReleaseEscrowRequest
    {
        public string AuthorizerId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public List<string> Signatures { get; set; } = new();
        public string DestinationWallet { get; set; } = string.Empty;
    }

    public class RefundEscrowRequest
    {
        public string AuthorizerId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public List<string> Signatures { get; set; } = new();
    }

    public class EscrowListFilter
    {
        public string? State { get; set; }
        public string? DepositorId { get; set; }
        public string? BeneficiaryId { get; set; }
        public string? Chain { get; set; }
        public DateTime? CreatedAfter { get; set; }
        public DateTime? CreatedBefore { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class EscrowContractResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ConditionVerificationResult
    {
        public bool Success { get; set; }
        public string ConditionId { get; set; } = string.Empty;
        public bool IsMet { get; set; }
        public string VerificationHash { get; set; } = string.Empty;
        public string OracleResponse { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ComplianceVerificationResult
    {
        public bool Success { get; set; }
        public bool IsCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public List<ComplianceCheckResult> Checks { get; set; } = new();
        public string ProofHash { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ComplianceCheckResult
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Score { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class EscrowContractDetails
    {
        public string EscrowId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string DepositorId { get; set; } = string.Empty;
        public string BeneficiaryId { get; set; } = string.Empty;
        public string AgentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Chain { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? FundedAt { get; set; }
        public DateTime? ReleasedAt { get; set; }
        public DateTime? ExpirationDate { get; set; }
        public List<EscrowConditionStatus> Conditions { get; set; } = new();
        public List<string> AuthorizedSigners { get; set; } = new();
        public int RequiredSignatures { get; set; }
        public List<string> CollectedSignatures { get; set; } = new();
        public List<BlockchainAnchor> BlockchainAnchors { get; set; } = new();
        public ComplianceStatus ComplianceStatus { get; set; } = new();
    }

    public class EscrowConditionStatus
    {
        public string ConditionId { get; set; } = string.Empty;
        public string ConditionType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public bool IsMet { get; set; }
        public DateTime? MetAt { get; set; }
        public string VerificationProof { get; set; } = string.Empty;
    }

    public class BlockchainAnchor
    {
        public string Chain { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public DateTime AnchoredAt { get; set; }
        public string AnchorType { get; set; } = string.Empty;
    }

    public class ComplianceStatus
    {
        public bool IsCompliant { get; set; }
        public double Score { get; set; }
        public DateTime LastChecked { get; set; }
        public List<string> PassedChecks { get; set; } = new();
        public List<string> FailedChecks { get; set; } = new();
    }

    public class EscrowStatistics
    {
        public int TotalEscrows { get; set; }
        public int ActiveEscrows { get; set; }
        public int CompletedEscrows { get; set; }
        public int DisputedEscrows { get; set; }
        public int ExpiredEscrows { get; set; }
        public decimal TotalValueLocked { get; set; }
        public decimal TotalValueReleased { get; set; }
        public decimal TotalValueRefunded { get; set; }
        public TimeSpan AverageEscrowDuration { get; set; }
        public double SuccessRate { get; set; }
        public Dictionary<string, int> EscrowsByChain { get; set; } = new();
        public Dictionary<string, decimal> ValueByChain { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class BlockchainAnchorResult
    {
        public bool Success { get; set; }
        public string AnchorId { get; set; } = string.Empty;
        public string Chain { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public string MerkleRoot { get; set; } = string.Empty;
        public DateTime AnchoredAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowAuditEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Details { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}
