using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ILiquidityPoolRegistry
    {
        Task<LiquidityPoolInfo?> GetPoolAsync(string poolId, CancellationToken ct = default);
        Task<LiquidityPoolInfo?> GetPoolByBankAsync(string bankCode, CancellationToken ct = default);
        Task<IEnumerable<LiquidityPoolInfo>> GetAllPoolsAsync(CancellationToken ct = default);
        Task<LiquidityPoolInfo> RegisterOrUpdatePoolAsync(LiquidityPoolInfo pool, CancellationToken ct = default);
        Task<bool> ReserveCapacityAsync(string poolId, decimal amount, string allocationId, CancellationToken ct = default);
        Task<bool> ReleaseCapacityAsync(string poolId, decimal amount, string allocationId, CancellationToken ct = default);
        Task<LiquidityPoolSnapshot> GetPoolSnapshotAsync(string poolId, CancellationToken ct = default);
        Task<IEnumerable<CreditAllocationRecord>> GetPoolAllocationsAsync(string poolId, CancellationToken ct = default);
    }

    public class LiquidityPoolInfo
    {
        public string PoolId { get; set; } = string.Empty;
        public string PoolName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public decimal TotalCapacity { get; set; }
        public decimal AvailableCapacity { get; set; }
        public decimal ReservedCapacity { get; set; }
        public decimal UtilizationRate => TotalCapacity > 0 ? (ReservedCapacity / TotalCapacity) * 100 : 0;
        public string VaultId { get; set; } = string.Empty;
        public string Status { get; set; } = "ACTIVE";
        public bool OmniVisionEnabled { get; set; } = true;
        public bool TreasuryAttached { get; set; } = true;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class LiquidityPoolSnapshot
    {
        public string PoolId { get; set; } = string.Empty;
        public string PoolName { get; set; } = string.Empty;
        public decimal TotalCapacity { get; set; }
        public decimal AvailableCapacity { get; set; }
        public decimal ReservedCapacity { get; set; }
        public decimal UtilizationRate { get; set; }
        public int ActiveAllocations { get; set; }
        public decimal TotalAllocatedAmount { get; set; }
        public DateTime SnapshotTimestamp { get; set; } = DateTime.UtcNow;
        public string Status { get; set; } = "HEALTHY";
        public List<string> Warnings { get; set; } = new();
    }

    public class CreditAllocationRecord
    {
        public string AllocationId { get; set; } = string.Empty;
        public string PoolId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string AllocationStatus { get; set; } = "ACTIVE";
        public DateTime AllocatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
    }
}
