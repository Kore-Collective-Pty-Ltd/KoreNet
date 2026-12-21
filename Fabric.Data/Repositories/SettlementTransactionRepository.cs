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
    public class SettlementTransactionRepository : ISettlementTransactionRepository
    {
        private readonly FabricDbContext _context;
        private readonly ILogger<SettlementTransactionRepository> _logger;

        public SettlementTransactionRepository(
            FabricDbContext context,
            ILogger<SettlementTransactionRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<SettlementTransactionEntity> CreateAsync(SettlementTransactionEntity entity, CancellationToken ct = default)
        {
            entity.Id = Guid.Empty;
            entity.CreatedAt = DateTime.UtcNow;
            entity.RetryCount = 0;

            _context.SettlementTransactions.Add(entity);
            await _context.SaveChangesAsync(ct);

            _logger.LogInformation("Created settlement transaction {Id} for payment {PaymentId}", 
                entity.Id, entity.PaymentId);

            return entity;
        }

        public async Task<SettlementTransactionEntity?> GetAsync(Guid id, CancellationToken ct = default)
        {
            return await _context.SettlementTransactions
                .FirstOrDefaultAsync(s => s.Id == id, ct);
        }

        public async Task<SettlementTransactionEntity?> GetByPaymentIdAsync(string paymentId, CancellationToken ct = default)
        {
            return await _context.SettlementTransactions
                .FirstOrDefaultAsync(s => s.PaymentId == paymentId, ct);
        }

        public async Task<List<SettlementTransactionEntity>> GetPendingForPostAsync(int limit = 100, CancellationToken ct = default)
        {
            return await _context.SettlementTransactions
                .Where(s => (s.Status == "SETTLEMENT_PENDING_GL_POST" || s.Status == "SETTLED" || s.Status == "BANK_ACCEPTED") && !s.GlPosted)
                .OrderBy(s => s.CreatedAt)
                .Take(limit)
                .ToListAsync(ct);
        }

        public async Task<bool> UpdateAsync(SettlementTransactionEntity entity, CancellationToken ct = default)
        {
            try
            {
                _context.SettlementTransactions.Update(entity);
                await _context.SaveChangesAsync(ct);
                return true;
            }
            catch (DbUpdateConcurrencyException ex)
            {
                _logger.LogWarning(ex, "Concurrency conflict updating settlement transaction {Id}", entity.Id);
                return false;
            }
        }

        public async Task<bool> MarkAsPostedAsync(Guid id, DateTime postedAt, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.GlPosted = true;
            entity.PostedAt = postedAt;
            // GL posting is internal bookkeeping, not settlement evidence. Only an
            // entity already carrying settlement evidence (SettledAt set by an
            // evidence-backed path) may report SETTLED; otherwise report POSTED.
            if (entity.SettledAt.HasValue)
                entity.Status = "SETTLED";
            else
                entity.Status = "POSTED";
            return await UpdateAsync(entity, ct);
        }

        public async Task<bool> MarkAsReconciledAsync(Guid id, DateTime reconciledAt, CancellationToken ct = default)
        {
            var entity = await GetAsync(id, ct);
            if (entity == null)
                return false;

            entity.ReconciledAt = reconciledAt;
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
    }
}
