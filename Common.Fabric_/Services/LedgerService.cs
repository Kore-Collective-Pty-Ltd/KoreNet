using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Entities;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Ledger Service - Version 7.7.7
    /// Handles ledger operations with immutability constraints.
    /// Part of the Omega Prompt Foundational Invariants Layer.
    /// 
    /// Key Principle: No rollback. Only append.
    /// </summary>
    public class LedgerService : ILedgerService
    {
        private readonly ILogger<LedgerService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly FabricDbContext _db;

        public LedgerService(
            ILogger<LedgerService> logger,
            IAuditTrail auditTrail,
            FabricDbContext db)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _db = db;
        }

        public async Task<LedgerEntryResult> CreateLedgerEntryAsync(
            LedgerEntryRequest request,
            CancellationToken ct = default)
        {
            var result = new LedgerEntryResult
            {
                EntryId = Guid.NewGuid(),
                KoreId = request.KoreId,
                VaultId = request.VaultId,
                EntryType = request.EntryType,
                Amount = request.Amount,
                Currency = request.Currency,
                Direction = request.Direction,
                CreatedAt = DateTime.UtcNow
            };

            try
            {
                // Check if KoreId is frozen
                var koreIdStr = request.KoreId.ToString();
                if (await _db.LedgerFrozenKoreIds.AsNoTracking().AnyAsync(f => f.KoreId == koreIdStr, ct))
                {
                    _logger.LogWarning("LEDGER: Cannot create entry - KoreId {KoreId} is frozen", request.KoreId);
                    result.Success = false;
                    return result;
                }

                _logger.LogInformation("LEDGER: Creating entry for {KoreId}, Amount: {Amount} {Currency}, Direction: {Direction}",
                    request.KoreId, request.Amount, request.Currency, request.Direction);

                // Get previous entry hash for chain integrity
                result.PreviousEntryHash = await _db.ShadowLedgerEntries
                    .AsNoTracking()
                    .Where(e => e.KoreId == koreIdStr)
                    .OrderByDescending(e => e.CreatedAt)
                    .Select(e => e.EntryHash)
                    .FirstOrDefaultAsync(ct);

                // Generate entry hash
                var hashData = $"{result.EntryId}:{result.KoreId}:{result.Amount}:{result.Currency}:{result.Direction}:{result.CreatedAt:O}:{result.PreviousEntryHash}";
                using var sha256 = SHA256.Create();
                var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashData));
                result.EntryHash = Convert.ToHexString(hashBytes);

                // Compute balance from existing entries
                // Amount is decimal; summing via double loses cents on large balances.
                var creditSum = await _db.ShadowLedgerEntries.AsNoTracking()
                    .Where(e => e.VaultId == request.VaultId && e.Currency == request.Currency && e.Direction == "CREDIT")
                    .SumAsync(e => (decimal?)e.Amount, ct) ?? 0m;
                var debitSum = await _db.ShadowLedgerEntries.AsNoTracking()
                    .Where(e => e.VaultId == request.VaultId && e.Currency == request.Currency && e.Direction == "DEBIT")
                    .SumAsync(e => (decimal?)e.Amount, ct) ?? 0m;
                var currentBalance = creditSum - debitSum;

                var balanceAfter = request.Direction == "CREDIT"
                    ? currentBalance + request.Amount
                    : currentBalance - request.Amount;

                // Store entry (append-only)
                var entity = new LedgerEntryEntity
                {
                    EntryId = result.EntryId.ToString(),
                    KoreId = koreIdStr,
                    VaultId = result.VaultId,
                    EntryType = result.EntryType ?? string.Empty,
                    Amount = result.Amount,
                    Currency = result.Currency,
                    Direction = result.Direction,
                    CreatedAt = new DateTimeOffset(result.CreatedAt, TimeSpan.Zero),
                    PreviousEntryHash = result.PreviousEntryHash,
                    EntryHash = result.EntryHash,
                    BalanceAfter = balanceAfter
                };
                _db.ShadowLedgerEntries.Add(entity);
                await _db.SaveChangesAsync(ct);

                result.BalanceAfter = balanceAfter;
                result.Success = true;

                await _auditTrail.LogAsync("LedgerEntryCreated", new
                {
                    result.EntryId,
                    result.KoreId,
                    result.VaultId,
                    result.Amount,
                    result.Currency,
                    result.Direction,
                    result.EntryHash,
                    result.BalanceAfter
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER: Failed to create entry for {KoreId}", request.KoreId);
                throw;
            }
        }

        public async Task<LedgerEntryResult> GetLedgerEntryAsync(
            Guid entryId,
            CancellationToken ct = default)
        {
            var entity = await _db.ShadowLedgerEntries
                .AsNoTracking()
                .FirstOrDefaultAsync(e => e.EntryId == entryId.ToString(), ct);

            if (entity == null)
            {
                return new LedgerEntryResult
                {
                    EntryId = entryId,
                    Success = false
                };
            }

            return ToDomain(entity);
        }

        public async Task<List<LedgerEntryResult>> GetLedgerEntriesByKoreIdAsync(
            Guid koreId,
            CancellationToken ct = default)
        {
            var koreIdStr = koreId.ToString();
            var entities = await _db.ShadowLedgerEntries
                .AsNoTracking()
                .Where(e => e.KoreId == koreIdStr)
                .OrderByDescending(e => e.CreatedAt)
                .ToListAsync(ct);

            return entities.Select(ToDomain).ToList();
        }

        public async Task<LedgerBalanceResult> GetLedgerBalanceAsync(
            string vaultId,
            string currency,
            CancellationToken ct = default)
        {
            var creditSum = await _db.ShadowLedgerEntries.AsNoTracking()
                .Where(e => e.VaultId == vaultId && e.Currency == currency && e.Direction == "CREDIT")
                .SumAsync(e => (decimal?)e.Amount, ct) ?? 0m;
            var debitSum = await _db.ShadowLedgerEntries.AsNoTracking()
                .Where(e => e.VaultId == vaultId && e.Currency == currency && e.Direction == "DEBIT")
                .SumAsync(e => (decimal?)e.Amount, ct) ?? 0m;
            var available = creditSum - debitSum;

            return new LedgerBalanceResult
            {
                VaultId = vaultId,
                Currency = currency,
                AvailableBalance = available,
                PendingBalance = 0,
                FrozenBalance = 0,
                TotalBalance = available,
                AsOf = DateTime.UtcNow,
                Success = true
            };
        }

        public async Task<bool> FreezeUpstreamMutationAsync(
            Guid koreId,
            string reason,
            CancellationToken ct = default)
        {
            _logger.LogWarning("LEDGER: Freezing upstream mutation for {KoreId}. Reason: {Reason}", koreId, reason);

            var koreIdStr = koreId.ToString();
            var existing = await _db.LedgerFrozenKoreIds
                .FirstOrDefaultAsync(f => f.KoreId == koreIdStr, ct);
            if (existing == null)
            {
                _db.LedgerFrozenKoreIds.Add(new LedgerFrozenKoreIdEntity
                {
                    KoreId = koreIdStr,
                    FrozenAt = DateTimeOffset.UtcNow,
                    Reason = reason
                });
                await _db.SaveChangesAsync(ct);
            }

            await _auditTrail.LogAsync("UpstreamMutationFrozen", new
            {
                KoreId = koreId,
                Reason = reason,
                FrozenAt = DateTime.UtcNow
            });

            return true;
        }

        public async Task<bool> UnfreezeUpstreamMutationAsync(
            Guid koreId,
            string reason,
            CancellationToken ct = default)
        {
            _logger.LogWarning("LEDGER: Unfreezing upstream mutation for {KoreId}. Reason: {Reason}", koreId, reason);

            var koreIdStr = koreId.ToString();
            var entity = await _db.LedgerFrozenKoreIds
                .FirstOrDefaultAsync(f => f.KoreId == koreIdStr, ct);
            if (entity != null)
            {
                _db.LedgerFrozenKoreIds.Remove(entity);
                await _db.SaveChangesAsync(ct);
            }

            await _auditTrail.LogAsync("UpstreamMutationUnfrozen", new
            {
                KoreId = koreId,
                Reason = reason,
                UnfrozenAt = DateTime.UtcNow
            });

            return true;
        }

        public async Task<LedgerValidationResult> ValidateLedgerIntegrityAsync(
            Guid koreId,
            CancellationToken ct = default)
        {
            var result = new LedgerValidationResult
            {
                KoreId = koreId,
                ValidatedAt = DateTime.UtcNow
            };

            try
            {
                var koreIdStr = koreId.ToString();
                var entries = await _db.ShadowLedgerEntries
                    .AsNoTracking()
                    .Where(e => e.KoreId == koreIdStr)
                    .OrderBy(e => e.CreatedAt)
                    .ToListAsync(ct);

                result.TotalEntries = entries.Count;
                result.ValidEntries = 0;
                result.InvalidEntries = 0;

                string? previousHash = null;
                foreach (var entry in entries)
                {
                    // Verify chain integrity
                    if (entry.PreviousEntryHash != previousHash)
                    {
                        result.InvalidEntries++;
                        result.ValidationErrors.Add($"Entry {entry.EntryId}: Previous hash mismatch");
                    }
                    else
                    {
                        result.ValidEntries++;
                    }

                    previousHash = entry.EntryHash;
                }

                result.IsValid = result.InvalidEntries == 0;

                await _auditTrail.LogAsync("LedgerIntegrityValidated", new
                {
                    result.KoreId,
                    result.IsValid,
                    result.TotalEntries,
                    result.ValidEntries,
                    result.InvalidEntries
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER: Failed to validate integrity for {KoreId}", koreId);
                result.IsValid = false;
                result.ValidationErrors.Add($"Validation failed: {ex.Message}");
                return result;
            }
        }

        private static LedgerEntryResult ToDomain(LedgerEntryEntity entity)
        {
            return new LedgerEntryResult
            {
                EntryId = Guid.Parse(entity.EntryId),
                KoreId = Guid.Parse(entity.KoreId),
                VaultId = entity.VaultId,
                EntryType = entity.EntryType,
                Amount = entity.Amount,
                Currency = entity.Currency,
                Direction = entity.Direction,
                CreatedAt = entity.CreatedAt.UtcDateTime,
                PreviousEntryHash = entity.PreviousEntryHash,
                EntryHash = entity.EntryHash,
                BalanceAfter = entity.BalanceAfter,
                Success = true
            };
        }
    }
}
