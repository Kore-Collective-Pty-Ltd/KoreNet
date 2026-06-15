using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace Fabric.Data.Repositories
{
    public class VaultForcedCreditRepository : IVaultForcedCreditRepository
    {
        private readonly FabricDbContext _context;
        private readonly ILogger<VaultForcedCreditRepository> _logger;

        public VaultForcedCreditRepository(
            FabricDbContext context,
            ILogger<VaultForcedCreditRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<VaultForcedCreditEntity> CreateAsync(VaultForcedCreditEntity entity, CancellationToken ct = default)
        {
            entity.Id = Guid.Empty;
            entity.CreatedAt = DateTime.UtcNow;
            entity.RetryCount = 0;

            _context.VaultForcedCredits.Add(entity);
            await _context.SaveChangesAsync(ct);

            _logger.LogInformation("Created vault forced credit {Id} for vault {VaultId} with correlation {CorrelationId}",
                entity.Id, entity.VaultId, entity.CorrelationId);

            return entity;
        }

        public async Task<VaultForcedCreditEntity?> GetAsync(Guid id, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .FirstOrDefaultAsync(f => f.Id == id, ct);
        }

        public async Task<VaultForcedCreditEntity?> GetByCorrelationIdAsync(string correlationId, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .FirstOrDefaultAsync(f => f.CorrelationId == correlationId, ct);
        }

        public async Task<VaultForcedCreditEntity?> GetByUetrAsync(string uetr, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .FirstOrDefaultAsync(f => f.Uetr == uetr, ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetByVaultIdAsync(string vaultId, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .Where(f => f.VaultId == vaultId)
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetByLookbackAsync(int lookbackHours, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddHours(-lookbackHours);
            return await _context.VaultForcedCredits
                .Where(f => f.CreatedAt >= cutoff)
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetByLookbackAndCurrencyAsync(int lookbackHours, string currency, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddHours(-lookbackHours);
            return await _context.VaultForcedCredits
                .Where(f => f.CreatedAt >= cutoff && f.Currency == currency)
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetByLookbackAndBankAsync(int lookbackHours, string bankName, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddHours(-lookbackHours);
            return await _context.VaultForcedCredits
                .Where(f => f.CreatedAt >= cutoff && f.TargetBankName == bankName)
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetByStatusAsync(string status, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .Where(f => f.Status == status)
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetByClassificationAsync(string classification, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .Where(f => f.Classification == classification)
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetPendingAsync(int limit = 100, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .Where(f => f.Status == "PENDING" || f.Status == "IN_PROGRESS")
                .OrderBy(f => f.CreatedAt)
                .Take(limit)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetStuckInVaultAsync(int lookbackHours, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddHours(-lookbackHours);
            return await _context.VaultForcedCredits
                .Where(f => f.CreatedAt >= cutoff && f.Classification == "IN_VAULT_ONLY")
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetStuckInSettlementAsync(int lookbackHours, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddHours(-lookbackHours);
            return await _context.VaultForcedCredits
                .Where(f => f.CreatedAt >= cutoff && f.Classification == "IN_UNIVERSAL_SETTLEMENT_PENDING_BANK")
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetStuckInBankAsync(int lookbackHours, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddHours(-lookbackHours);
            return await _context.VaultForcedCredits
                .Where(f => f.CreatedAt >= cutoff && f.Classification == "IN_BANK_COMMON_OR_SUSPENSE")
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<List<VaultForcedCreditEntity>> GetNotVisibleAsync(int lookbackHours, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddHours(-lookbackHours);
            return await _context.VaultForcedCredits
                .Where(f => f.CreatedAt >= cutoff && f.Classification == "ON_CUSTOMER_LEDGER_NOT_VISIBLE")
                .OrderByDescending(f => f.CreatedAt)
                .ToListAsync(ct);
        }

        public async Task<bool> UpdateAsync(VaultForcedCreditEntity entity, CancellationToken ct = default)
        {
            try
            {
                entity.UpdatedAt = DateTime.UtcNow;
                _context.VaultForcedCredits.Update(entity);
                await _context.SaveChangesAsync(ct);
                return true;
            }
            catch (DbUpdateConcurrencyException ex)
            {
                _logger.LogWarning(ex, "Concurrency conflict updating vault forced credit {Id}", entity.Id);
                return false;
            }
        }

        public async Task<bool> UpdateStatusAsync(Guid id, string status, string? classification, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.Status = status;
            if (classification != null)
                entity.Classification = classification;
            return await UpdateAsync(entity, ct);
        }

        public async Task<bool> UpdateLickSignaturesAsync(Guid id, string? sovereignLick, string? standardLick, string? universalLick, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            if (sovereignLick != null)
                entity.SovereignLickSignature = sovereignLick;
            if (standardLick != null)
                entity.StandardLickSignature = standardLick;
            if (universalLick != null)
                entity.UniversalLickSignature = universalLick;
            return await UpdateAsync(entity, ct);
        }

        public async Task<bool> MarkAsSettledAsync(Guid id, DateTime settledAt, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.SettledAt = settledAt;
            entity.Status = "SETTLED";
            return await UpdateAsync(entity, ct);
        }

        public async Task<bool> MarkAsPostedAsync(Guid id, DateTime postedAt, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.PostedAt = postedAt;
            entity.CustomerLedgerStatus = "POSTED";
            return await UpdateAsync(entity, ct);
        }

        public async Task<bool> MarkAsVisibleAsync(Guid id, DateTime visibleAt, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.VisibleAt = visibleAt;
            entity.VisibilityStatus = "VISIBLE";
            entity.Classification = "VISIBLE_AND_SPENDABLE";
            return await UpdateAsync(entity, ct);
        }

        public async Task<bool> MarkAsSpendableAsync(Guid id, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.IsSpendable = true;
            entity.Status = "COMPLETED";
            entity.Classification = "VISIBLE_AND_SPENDABLE";
            return await UpdateAsync(entity, ct);
        }

        public async Task<bool> RecordErrorAsync(Guid id, string error, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.LastError = error;
            entity.RetryCount++;
            return await UpdateAsync(entity, ct);
        }

        public async Task<int> GetCountByStatusAsync(string status, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .CountAsync(f => f.Status == status, ct);
        }

        public async Task<decimal> GetTotalAmountByStatusAsync(string status, string currency, CancellationToken ct = default)
        {
            return await _context.VaultForcedCredits
                .Where(f => f.Status == status && f.Currency == currency)
                .SumAsync(f => f.Amount, ct);
        }
    }
}
