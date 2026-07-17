using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ICreditAllocationService
    {
        Task<CreditAllocationResult> AllocateAsync(CreditAllocationRequest request, CancellationToken ct = default);
        Task<CreditAllocationResult> GetAllocationAsync(string allocationId, CancellationToken ct = default);
        Task<IEnumerable<CreditAllocationResult>> GetAllocationsByAccountAsync(string accountNumber, CancellationToken ct = default);
        Task<bool> RevokeAllocationAsync(string allocationId, CancellationToken ct = default);
    }

    public class CreditAllocationRequest
    {
        public string AllocationId { get; set; } = string.Empty;
        public string PairingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public decimal CreditLineAmount { get; set; }
        public string CreditLineType { get; set; } = "OVERDRAFT";
        public string Currency { get; set; } = "ZAR";
        public bool MergeWithAccount { get; set; } = true;
        public bool EnableOverdraft { get; set; } = true;
        public bool AutoApproval { get; set; } = true;
        public string Bank { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string LiquidityPoolId { get; set; } = string.Empty;
    }

    public class CreditAllocationResult
    {
        public bool Success { get; set; }
        public string AllocationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string LiquidityPoolId { get; set; } = string.Empty;
        public string LiquidityPoolName { get; set; } = string.Empty;
        public decimal EffectiveLimit { get; set; }
        public decimal PoolAvailableCapacity { get; set; }
        public decimal PoolUtilizationRate { get; set; }
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public bool MergedWithAccount { get; set; }
        public bool OverdraftEnabled { get; set; }
        public string Error { get; set; } = string.Empty;
        public DateTime AllocatedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}
