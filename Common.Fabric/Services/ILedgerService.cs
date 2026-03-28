using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Ledger Service - Version 77777.7.7
    /// Handles ledger operations with immutability constraints.
    /// No rollback. Only append.
    /// </summary>
    public interface ILedgerService
    {
        Task<LedgerEntryResult> CreateLedgerEntryAsync(LedgerEntryRequest request, CancellationToken ct = default);
        Task<LedgerEntryResult> GetLedgerEntryAsync(Guid entryId, CancellationToken ct = default);
        Task<List<LedgerEntryResult>> GetLedgerEntriesByKoreIdAsync(Guid koreId, CancellationToken ct = default);
        Task<LedgerBalanceResult> GetLedgerBalanceAsync(string vaultId, string currency, CancellationToken ct = default);
        Task<bool> FreezeUpstreamMutationAsync(Guid koreId, string reason, CancellationToken ct = default);
        Task<bool> UnfreezeUpstreamMutationAsync(Guid koreId, string reason, CancellationToken ct = default);
        Task<LedgerValidationResult> ValidateLedgerIntegrityAsync(Guid koreId, CancellationToken ct = default);
    }

    public class LedgerEntryRequest
    {
        public Guid KoreId { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Direction { get; set; } = string.Empty;
        public string? Reference { get; set; }
        public string? Description { get; set; }
        public string ActorId { get; set; } = string.Empty;
        public string? CorrelationId { get; set; }
    }

    public class LedgerEntryResult
    {
        public Guid EntryId { get; set; }
        public Guid KoreId { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Direction { get; set; } = string.Empty;
        public decimal BalanceAfter { get; set; }
        public DateTime CreatedAt { get; set; }
        public string EntryHash { get; set; } = string.Empty;
        public string? PreviousEntryHash { get; set; }
        public bool Success { get; set; }
    }

    public class LedgerBalanceResult
    {
        public string VaultId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal FrozenBalance { get; set; }
        public decimal TotalBalance { get; set; }
        public DateTime AsOf { get; set; }
        public bool Success { get; set; }
    }

    public class LedgerValidationResult
    {
        public Guid KoreId { get; set; }
        public bool IsValid { get; set; }
        public int TotalEntries { get; set; }
        public int ValidEntries { get; set; }
        public int InvalidEntries { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
        public DateTime ValidatedAt { get; set; }
    }
}
