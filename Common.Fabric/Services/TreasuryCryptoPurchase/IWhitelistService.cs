using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface IWhitelistService
    {
        Task<bool> IsAddressWhitelistedAsync(
            string address,
            string network,
            CancellationToken ct = default);

        Task<WhitelistEntry?> GetWhitelistEntryAsync(
            string address,
            string network,
            CancellationToken ct = default);

        Task<List<WhitelistEntry>> GetWhitelistedAddressesAsync(
            string network,
            CancellationToken ct = default);

        Task<WhitelistAddResult> AddToWhitelistAsync(
            string address,
            string network,
            string label,
            string addedByKoreId,
            CancellationToken ct = default);

        Task<bool> RemoveFromWhitelistAsync(
            string address,
            string network,
            string removedByKoreId,
            CancellationToken ct = default);
    }

    public class WhitelistEntry
    {
        public Guid Id { get; set; }
        public string Address { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string Label { get; set; } = string.Empty;
        public string AddedByKoreId { get; set; } = string.Empty;
        public DateTime AddedAt { get; set; }
        public bool IsActive { get; set; }
        public bool SanctionsScreened { get; set; }
        public DateTime? LastSanctionsCheckAt { get; set; }
    }

    public class WhitelistAddResult
    {
        public bool Success { get; set; }
        public Guid? EntryId { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
