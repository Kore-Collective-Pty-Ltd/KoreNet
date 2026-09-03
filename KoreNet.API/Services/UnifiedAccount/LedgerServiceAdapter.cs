using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using CF = Common.Fabric.Services;

namespace KoreNet.API.Services.UnifiedAccount
{
    /// <summary>
    /// Host-side <see cref="CF.ILedgerService"/> for the unified account orchestrator.
    /// Common.Fabric does not reference Fabric.Data, so it cannot compile its own
    /// ledger implementation and leaves this to the host.
    /// Reads are served from the shadow ledger; ledger mutation is not exposed here.
    /// </summary>
    public sealed class LedgerServiceAdapter : CF.ILedgerService
    {
        private const string MutationNotAvailable =
            "Ledger mutation is not available through the unified account host adapter; " +
            "use the governed ledger runbook path.";

        private readonly FabricDbContext _db;

        public LedgerServiceAdapter(FabricDbContext db)
        {
            _db = db;
        }

        public Task<CF.LedgerEntryResult> CreateLedgerEntryAsync(
            CF.LedgerEntryRequest request,
            CancellationToken ct = default) =>
            throw new NotSupportedException(MutationNotAvailable);

        public Task<bool> FreezeUpstreamMutationAsync(
            Guid koreId,
            string reason,
            CancellationToken ct = default) =>
            throw new NotSupportedException(MutationNotAvailable);

        public Task<bool> UnfreezeUpstreamMutationAsync(
            Guid koreId,
            string reason,
            CancellationToken ct = default) =>
            throw new NotSupportedException(MutationNotAvailable);

        public async Task<CF.LedgerEntryResult> GetLedgerEntryAsync(
            Guid entryId,
            CancellationToken ct = default)
        {
            var id = entryId.ToString();
            var entry = await _db.ShadowLedgerEntries.AsNoTracking()
                .FirstOrDefaultAsync(e => e.EntryId == id, ct);

            return entry is null
                ? new CF.LedgerEntryResult { EntryId = entryId, Success = false }
                : Map(entry);
        }

        public async Task<List<CF.LedgerEntryResult>> GetLedgerEntriesByKoreIdAsync(
            Guid koreId,
            CancellationToken ct = default)
        {
            var id = koreId.ToString();
            var entries = await _db.ShadowLedgerEntries.AsNoTracking()
                .Where(e => e.KoreId == id)
                .OrderBy(e => e.CreatedAt)
                .ToListAsync(ct);

            return entries.Select(Map).ToList();
        }

        public async Task<CF.LedgerBalanceResult> GetLedgerBalanceAsync(
            string vaultId,
            string currency,
            CancellationToken ct = default)
        {
            var credits = await _db.ShadowLedgerEntries.AsNoTracking()
                .Where(e => e.VaultId == vaultId && e.Currency == currency && e.Direction == "CREDIT")
                .SumAsync(e => (double?)e.Amount, ct) ?? 0d;
            var debits = await _db.ShadowLedgerEntries.AsNoTracking()
                .Where(e => e.VaultId == vaultId && e.Currency == currency && e.Direction == "DEBIT")
                .SumAsync(e => (double?)e.Amount, ct) ?? 0d;

            var available = (decimal)(credits - debits);

            return new CF.LedgerBalanceResult
            {
                VaultId = vaultId,
                Currency = currency,
                AvailableBalance = available,
                TotalBalance = available,
                AsOf = DateTime.UtcNow,
                Success = true
            };
        }

        public async Task<CF.LedgerValidationResult> ValidateLedgerIntegrityAsync(
            Guid koreId,
            CancellationToken ct = default)
        {
            var id = koreId.ToString();
            var entries = await _db.ShadowLedgerEntries.AsNoTracking()
                .Where(e => e.KoreId == id)
                .OrderBy(e => e.CreatedAt)
                .ToListAsync(ct);

            var result = new CF.LedgerValidationResult
            {
                KoreId = koreId,
                TotalEntries = entries.Count,
                ValidatedAt = DateTime.UtcNow
            };

            string? expectedPrevious = null;
            foreach (var entry in entries)
            {
                var linked = expectedPrevious is null
                    || string.Equals(entry.PreviousEntryHash, expectedPrevious, StringComparison.Ordinal);

                if (linked && !string.IsNullOrWhiteSpace(entry.EntryHash))
                {
                    result.ValidEntries++;
                }
                else
                {
                    result.InvalidEntries++;
                    result.ValidationErrors.Add($"Broken hash chain at entry {entry.EntryId}.");
                }

                expectedPrevious = entry.EntryHash;
            }

            result.IsValid = result.InvalidEntries == 0;
            return result;
        }

        private static CF.LedgerEntryResult Map(Fabric.Data.Entities.LedgerEntryEntity entry) => new()
        {
            EntryId = Guid.TryParse(entry.EntryId, out var parsed) ? parsed : Guid.Empty,
            KoreId = Guid.TryParse(entry.KoreId, out var koreId) ? koreId : Guid.Empty,
            VaultId = entry.VaultId,
            EntryType = entry.EntryType,
            Amount = (decimal)entry.Amount,
            Currency = entry.Currency,
            Direction = entry.Direction,
            BalanceAfter = (decimal)entry.BalanceAfter,
            CreatedAt = entry.CreatedAt.UtcDateTime,
            EntryHash = entry.EntryHash,
            PreviousEntryHash = entry.PreviousEntryHash,
            Success = true
        };
    }
}
