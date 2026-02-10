using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities.Dashboard;
using System.Security.Cryptography;

namespace Fabric.Data.Repositories.Dashboard
{
    public class TransactionCaseRepository : ITransactionCaseRepository
    {
        private readonly FabricDbContext _context;

        public TransactionCaseRepository(FabricDbContext context)
        {
            _context = context;
        }

        public async Task<TransactionCaseEntity?> GetByIdAsync(Guid id)
        {
            return await _context.TransactionCases.FindAsync(id);
        }

        public async Task<TransactionCaseEntity?> GetByKoreIdAsync(string koreId)
        {
            return await _context.TransactionCases
                .FirstOrDefaultAsync(t => t.KoreId == koreId);
        }

        public async Task<TransactionCaseEntity?> GetByCorrelationIdAsync(Guid correlationId)
        {
            return await _context.TransactionCases
                .FirstOrDefaultAsync(t => t.CorrelationId == correlationId);
        }

        public async Task<TransactionCaseEntity?> GetByUetrAsync(Guid uetr)
        {
            return await _context.TransactionCases
                .FirstOrDefaultAsync(t => t.Uetr == uetr);
        }

        public async Task<TransactionCaseEntity> CreateAsync(TransactionCaseEntity entity)
        {
            entity.Id = new Guid(RandomNumberGenerator.GetBytes(16));
            entity.CreatedAt = DateTime.UtcNow;
            entity.TierEnteredAt = DateTime.UtcNow;
            _context.TransactionCases.Add(entity);
            await _context.SaveChangesAsync();
            return entity;
        }

        public async Task UpdateAsync(TransactionCaseEntity entity)
        {
            entity.UpdatedAt = DateTime.UtcNow;
            _context.TransactionCases.Update(entity);
            await _context.SaveChangesAsync();
        }

        public async Task DeleteAsync(Guid id)
        {
            var entity = await GetByIdAsync(id);
            if (entity != null)
            {
                _context.TransactionCases.Remove(entity);
                await _context.SaveChangesAsync();
            }
        }

        public async Task<bool> ExistsAsync(string koreId)
        {
            return await _context.TransactionCases.AnyAsync(t => t.KoreId == koreId);
        }

        public async Task<List<TransactionCaseEntity>> GetAllAsync()
        {
            return await _context.TransactionCases
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<List<TransactionCaseEntity>> GetByTierAsync(int tier)
        {
            return await _context.TransactionCases
                .Where(t => t.Tier == tier)
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<List<TransactionCaseEntity>> GetByTierMinAsync(int minTier)
        {
            return await _context.TransactionCases
                .Where(t => t.Tier >= minTier)
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<List<TransactionCaseEntity>> GetByMaterialityAsync(string materiality)
        {
            return await _context.TransactionCases
                .Where(t => t.Materiality == materiality)
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<List<TransactionCaseEntity>> GetByAckStatusAsync(string ackStatus)
        {
            return await _context.TransactionCases
                .Where(t => t.AckStatus == ackStatus)
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<List<TransactionCaseEntity>> GetByBankAsync(string bank)
        {
            return await _context.TransactionCases
                .Where(t => t.Bank == bank)
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<List<TransactionCaseEntity>> GetByOwnerAsync(string owner)
        {
            return await _context.TransactionCases
                .Where(t => t.Owner == owner)
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<List<TransactionCaseEntity>> GetBySlaBreachedAsync()
        {
            return await _context.TransactionCases
                .Where(t => t.SlaDeadlineAt.HasValue && t.SlaDeadlineAt < DateTime.UtcNow)
                .OrderByDescending(t => t.TierEnteredAt)
                .ToListAsync();
        }

        public async Task<(List<TransactionCaseEntity> Items, int TotalCount)> GetPagedAsync(
            TransactionCaseQueryParams queryParams)
        {
            var query = _context.TransactionCases.AsQueryable();

            if (queryParams.MinTier.HasValue)
                query = query.Where(t => t.Tier >= queryParams.MinTier.Value);

            if (queryParams.MaxTier.HasValue)
                query = query.Where(t => t.Tier <= queryParams.MaxTier.Value);

            if (queryParams.Materiality != null && queryParams.Materiality.Length > 0)
                query = query.Where(t => queryParams.Materiality.Contains(t.Materiality));

            if (queryParams.AckStatus != null && queryParams.AckStatus.Length > 0)
                query = query.Where(t => queryParams.AckStatus.Contains(t.AckStatus));

            if (!string.IsNullOrEmpty(queryParams.Bank))
                query = query.Where(t => t.Bank == queryParams.Bank);

            if (!string.IsNullOrEmpty(queryParams.Channel))
                query = query.Where(t => t.Channel == queryParams.Channel);

            if (!string.IsNullOrEmpty(queryParams.Currency))
                query = query.Where(t => t.Currency == queryParams.Currency);

            if (!string.IsNullOrEmpty(queryParams.Owner))
                query = query.Where(t => t.Owner == queryParams.Owner);

            if (queryParams.Uetr.HasValue)
                query = query.Where(t => t.Uetr == queryParams.Uetr.Value);

            if (!string.IsNullOrEmpty(queryParams.SearchQuery))
                query = query.Where(t => t.KoreId.Contains(queryParams.SearchQuery) || 
                    t.Bank.Contains(queryParams.SearchQuery));

            if (queryParams.ValueDateFrom.HasValue)
                query = query.Where(t => t.ValueDate >= queryParams.ValueDateFrom.Value);

            if (queryParams.ValueDateTo.HasValue)
                query = query.Where(t => t.ValueDate <= queryParams.ValueDateTo.Value);

            if (queryParams.SlaDeadlineBefore.HasValue)
                query = query.Where(t => t.SlaDeadlineAt.HasValue && t.SlaDeadlineAt < queryParams.SlaDeadlineBefore.Value);

            if (queryParams.SlaBreached.HasValue && queryParams.SlaBreached.Value)
                query = query.Where(t => t.SlaDeadlineAt.HasValue && t.SlaDeadlineAt < DateTime.UtcNow);

            var totalCount = await query.CountAsync();

            query = queryParams.SortBy?.ToLower() switch
            {
                "tier" => queryParams.SortDescending ? query.OrderByDescending(t => t.Tier) : query.OrderBy(t => t.Tier),
                "amount" => queryParams.SortDescending ? query.OrderByDescending(t => t.Amount) : query.OrderBy(t => t.Amount),
                "bank" => queryParams.SortDescending ? query.OrderByDescending(t => t.Bank) : query.OrderBy(t => t.Bank),
                "value_date" => queryParams.SortDescending ? query.OrderByDescending(t => t.ValueDate) : query.OrderBy(t => t.ValueDate),
                "sla_deadline_at" => queryParams.SortDescending ? query.OrderByDescending(t => t.SlaDeadlineAt) : query.OrderBy(t => t.SlaDeadlineAt),
                "created_at" => queryParams.SortDescending ? query.OrderByDescending(t => t.CreatedAt) : query.OrderBy(t => t.CreatedAt),
                _ => queryParams.SortDescending ? query.OrderByDescending(t => t.TierEnteredAt) : query.OrderBy(t => t.TierEnteredAt)
            };

            var items = await query
                .Skip((queryParams.PageNumber - 1) * queryParams.PageSize)
                .Take(queryParams.PageSize)
                .ToListAsync();

            return (items, totalCount);
        }

        public async Task<List<BoardViewDto>> GetBoardViewAsync()
        {
            return await _context.TransactionCases
                .Where(t => t.Tier >= 2 && (t.Materiality == MaterialityLevels.HIGH || t.Materiality == MaterialityLevels.MEDIUM))
                .OrderByDescending(t => t.Tier)
                .ThenByDescending(t => t.TierEnteredAt)
                .Select(t => new BoardViewDto
                {
                    KoreId = t.KoreId,
                    Uetr = t.Uetr,
                    Bank = t.Bank,
                    Amount = t.Amount,
                    Currency = t.Currency,
                    Tier = t.Tier,
                    AckStatus = t.AckStatus,
                    SlaDeadlineAt = t.SlaDeadlineAt,
                    RiskFlags = t.RiskFlags,
                    NextAction = t.NextAction
                })
                .ToListAsync();
        }

        public async Task<List<RegulatorViewDto>> GetRegulatorViewAsync()
        {
            return await _context.TransactionCases
                .Where(t => t.Tier >= 3)
                .OrderByDescending(t => t.Tier)
                .ThenByDescending(t => t.TierEnteredAt)
                .Select(t => new RegulatorViewDto
                {
                    KoreId = t.KoreId,
                    Uetr = t.Uetr,
                    Bank = t.Bank,
                    Channel = t.Channel,
                    Amount = t.Amount,
                    Currency = t.Currency,
                    ValueDate = t.ValueDate,
                    PostedAt = t.PostedAt,
                    Tier = t.Tier,
                    AckStatus = t.AckStatus,
                    EvidencePackUris = t.EvidencePackUris,
                    AuditHashManifestUri = t.AuditHashManifestUri
                })
                .ToListAsync();
        }

        public async Task<List<OpsCockpitViewDto>> GetOpsCockpitViewAsync()
        {
            return await _context.TransactionCases
                .OrderByDescending(t => t.Tier)
                .ThenByDescending(t => t.TierEnteredAt)
                .Select(t => new OpsCockpitViewDto
                {
                    KoreId = t.KoreId,
                    Uetr = t.Uetr,
                    Bank = t.Bank,
                    Channel = t.Channel,
                    AckTypesSeen = t.AckTypesSeen,
                    Tier = t.Tier,
                    SlaDeadlineAt = t.SlaDeadlineAt,
                    LastResponseClassification = t.LastResponseClassification,
                    NextAction = t.NextAction
                })
                .ToListAsync();
        }

        public async Task<DashboardSummaryDto> GetSummaryAsync()
        {
            var now = DateTime.UtcNow;
            var cases = await _context.TransactionCases.ToListAsync();

            return new DashboardSummaryDto
            {
                TotalCases = cases.Count,
                Tier1Cases = cases.Count(c => c.Tier == 1),
                Tier2Cases = cases.Count(c => c.Tier == 2),
                Tier3Cases = cases.Count(c => c.Tier == 3),
                Tier4PlusCases = cases.Count(c => c.Tier >= 4),
                HighMaterialityCases = cases.Count(c => c.Materiality == MaterialityLevels.HIGH),
                MediumMaterialityCases = cases.Count(c => c.Materiality == MaterialityLevels.MEDIUM),
                LowMaterialityCases = cases.Count(c => c.Materiality == MaterialityLevels.LOW),
                AckReceivedCount = cases.Count(c => c.AckStatus == AckStatuses.ACK_RECEIVED),
                AckMissingCount = cases.Count(c => c.AckStatus == AckStatuses.ACK_MISSING),
                AckPartialCount = cases.Count(c => c.AckStatus == AckStatuses.ACK_PARTIAL),
                AckRejectedCount = cases.Count(c => c.AckStatus == AckStatuses.ACK_REJECTED),
                SlaBreachedCount = cases.Count(c => c.SlaDeadlineAt.HasValue && c.SlaDeadlineAt < now),
                GeneratedAt = now
            };
        }
    }
}
