using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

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
        private readonly Dictionary<Guid, LedgerEntryResult> _ledgerEntries;
        private readonly Dictionary<string, LedgerBalanceResult> _balances;
        private readonly HashSet<Guid> _frozenKoreIds;

        public LedgerService(
            ILogger<LedgerService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _ledgerEntries = new Dictionary<Guid, LedgerEntryResult>();
            _balances = new Dictionary<string, LedgerBalanceResult>();
            _frozenKoreIds = new HashSet<Guid>();
        }

        public async Task<LedgerEntryResult> CreateLedgerEntryAsync(
            LedgerEntryRequest request,
            CancellationToken ct = default)
        {
            var result = new LedgerEntryResult
            {
                EntryId = new Guid(RandomNumberGenerator.GetBytes(16)),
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
                if (_frozenKoreIds.Contains(request.KoreId))
                {
                    _logger.LogWarning("LEDGER: Cannot create entry - KoreId {KoreId} is frozen", request.KoreId);
                    result.Success = false;
                    return result;
                }

                _logger.LogInformation("LEDGER: Creating entry for {KoreId}, Amount: {Amount} {Currency}, Direction: {Direction}",
                    request.KoreId, request.Amount, request.Currency, request.Direction);

                // Get previous entry hash for chain integrity
                var previousEntries = _ledgerEntries.Values
                    .Where(e => e.KoreId == request.KoreId)
                    .OrderByDescending(e => e.CreatedAt)
                    .FirstOrDefault();

                result.PreviousEntryHash = previousEntries?.EntryHash;

                // Generate entry hash
                var hashData = $"{result.EntryId}:{result.KoreId}:{result.Amount}:{result.Currency}:{result.Direction}:{result.CreatedAt:O}:{result.PreviousEntryHash}";
                using var sha256 = SHA256.Create();
                var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashData));
                result.EntryHash = Convert.ToHexString(hashBytes);

                // Update balance
                var balanceKey = $"{request.VaultId}:{request.Currency}";
                if (!_balances.TryGetValue(balanceKey, out var balance))
                {
                    balance = new LedgerBalanceResult
                    {
                        VaultId = request.VaultId,
                        Currency = request.Currency,
                        AvailableBalance = 0,
                        PendingBalance = 0,
                        FrozenBalance = 0,
                        TotalBalance = 0
                    };
                    _balances[balanceKey] = balance;
                }

                if (request.Direction == "CREDIT")
                {
                    balance.AvailableBalance += request.Amount;
                    balance.TotalBalance += request.Amount;
                }
                else if (request.Direction == "DEBIT")
                {
                    balance.AvailableBalance -= request.Amount;
                    balance.TotalBalance -= request.Amount;
                }

                balance.AsOf = DateTime.UtcNow;
                result.BalanceAfter = balance.AvailableBalance;

                // Store entry (append-only)
                _ledgerEntries[result.EntryId] = result;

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
                result.Success = false;
                return result;
            }
        }

        public async Task<LedgerEntryResult> GetLedgerEntryAsync(
            Guid entryId,
            CancellationToken ct = default)
        {
            if (_ledgerEntries.TryGetValue(entryId, out var result))
            {
                return await Task.FromResult(result);
            }

            return new LedgerEntryResult
            {
                EntryId = entryId,
                Success = false
            };
        }

        public async Task<List<LedgerEntryResult>> GetLedgerEntriesByKoreIdAsync(
            Guid koreId,
            CancellationToken ct = default)
        {
            var results = _ledgerEntries.Values
                .Where(e => e.KoreId == koreId)
                .OrderByDescending(e => e.CreatedAt)
                .ToList();

            return await Task.FromResult(results);
        }

        public async Task<LedgerBalanceResult> GetLedgerBalanceAsync(
            string vaultId,
            string currency,
            CancellationToken ct = default)
        {
            var balanceKey = $"{vaultId}:{currency}";
            if (_balances.TryGetValue(balanceKey, out var balance))
            {
                balance.Success = true;
                return await Task.FromResult(balance);
            }

            return new LedgerBalanceResult
            {
                VaultId = vaultId,
                Currency = currency,
                AvailableBalance = 0,
                PendingBalance = 0,
                FrozenBalance = 0,
                TotalBalance = 0,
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

            _frozenKoreIds.Add(koreId);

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

            _frozenKoreIds.Remove(koreId);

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
                var entries = _ledgerEntries.Values
                    .Where(e => e.KoreId == koreId)
                    .OrderBy(e => e.CreatedAt)
                    .ToList();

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
    }
}
