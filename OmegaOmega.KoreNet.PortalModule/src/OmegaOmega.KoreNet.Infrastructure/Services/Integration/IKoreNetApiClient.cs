using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IKoreNetApiClient
    {
        Task<VaultResponse> GetVaultAsync(string vaultId, CancellationToken ct = default);
        Task<VaultResponse> CreateVaultAsync(CreateVaultRequest request, CancellationToken ct = default);
        Task<List<VaultResponse>> ListVaultsAsync(CancellationToken ct = default);
        Task<TransferResponse> InitiateTransferAsync(TransferRequest request, CancellationToken ct = default);
        Task<TransferResponse> GetTransferStatusAsync(string transferId, CancellationToken ct = default);
        Task<EscrowResponse> CreateEscrowAsync(EscrowRequest request, CancellationToken ct = default);
        Task<EscrowResponse> GetEscrowAsync(string escrowId, CancellationToken ct = default);
        Task<EscrowResponse> ReleaseEscrowAsync(string escrowId, CancellationToken ct = default);
        Task<SettlementResponse> InitiateSettlementAsync(SettlementRequest request, CancellationToken ct = default);
        Task<SettlementResponse> GetSettlementStatusAsync(string settlementId, CancellationToken ct = default);
        Task<ComplianceResponse> ValidateComplianceAsync(ComplianceRequest request, CancellationToken ct = default);
        Task<HealthResponse> GetHealthAsync(CancellationToken ct = default);
    }

    public class VaultResponse
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string OwnerId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> PairedWallets { get; set; } = new();
        public List<string> AuthorizedSigners { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class CreateVaultRequest
    {
        public string OwnerId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal InitialBalance { get; set; }
        public List<string> AuthorizedSigners { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class TransferRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public bool UseEscrow { get; set; } = true;
        public List<string> Signers { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class TransferResponse
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowRequest
    {
        public string DepositorId { get; set; } = string.Empty;
        public string BeneficiaryId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Chain { get; set; } = "ethereum";
        public List<string> Conditions { get; set; } = new();
        public string Purpose { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class EscrowResponse
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Chain { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public List<EscrowCondition> Conditions { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? ReleasedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowCondition
    {
        public string ConditionId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public bool IsMet { get; set; }
        public DateTime? MetAt { get; set; }
    }

    public class SettlementRequest
    {
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementType { get; set; } = "STANDARD";
        public List<string> Signers { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SettlementResponse
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentPhase { get; set; } = string.Empty;
        public List<SettlementPhase> Phases { get; set; } = new();
        public string ULLBroadcastId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SettlementPhase
    {
        public string Phase { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class ComplianceRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceJurisdiction { get; set; } = string.Empty;
        public string DestinationJurisdiction { get; set; } = string.Empty;
    }

    public class ComplianceResponse
    {
        public bool Success { get; set; }
        public bool IsCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public List<ComplianceCheck> Checks { get; set; } = new();
        public string ProofHash { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ComplianceCheck
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Score { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class HealthResponse
    {
        public bool IsHealthy { get; set; }
        public string Version { get; set; } = string.Empty;
        public Dictionary<string, ComponentHealth> Components { get; set; } = new();
        public DateTime Timestamp { get; set; }
    }

    public class ComponentHealth
    {
        public string Status { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public DateTime LastChecked { get; set; }
    }
}
