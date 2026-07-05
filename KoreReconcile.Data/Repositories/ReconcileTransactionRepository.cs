using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreReconcile.Data.Entities;

namespace KoreReconcile.Data.Repositories
{
    /// <summary>
    /// Repository implementation for ReconcileTransaction entities.
    /// </summary>
    public class ReconcileTransactionRepository : IReconcileTransactionRepository
    {
        private readonly ReconcileDbContext _context;
        private readonly ILogger<ReconcileTransactionRepository> _logger;

        public ReconcileTransactionRepository(ReconcileDbContext context, ILogger<ReconcileTransactionRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<ReconcileTransactionEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetByUetrAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var normalizedUetr = uetr.ToLowerInvariant();
            return await _context.Transactions
                .AsNoTracking()
                .FirstOrDefaultAsync(t => t.Uetr == normalizedUetr, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .FirstOrDefaultAsync(t => t.IdempotencyKey == idempotencyKey, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetByKoreIdAsync(string koreId, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .FirstOrDefaultAsync(t => t.KoreId == koreId, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetByCorrelationIdAsync(Guid correlationId, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .FirstOrDefaultAsync(t => t.CorrelationId == correlationId, cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetByStateAsync(string state, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => t.State == state)
                .OrderBy(t => t.CreatedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetByStatesAsync(IEnumerable<string> states, CancellationToken cancellationToken = default)
        {
            var stateList = states.ToList();
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => stateList.Contains(t.State))
                .OrderBy(t => t.CreatedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetPendingPollAsync(DateTime cutoffTime, int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => t.NextPollAt != null && t.NextPollAt <= cutoffTime)
                .Where(t => !t.State.StartsWith("CLOSED_") && t.State != "SETTLED_FINAL")
                .OrderBy(t => t.NextPollAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetByValueDateRangeAsync(DateTime startDate, DateTime endDate, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => t.ValueDate >= startDate && t.ValueDate <= endDate)
                .OrderBy(t => t.ValueDate)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetBySenderBankCodeAsync(string senderBankCode, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => t.SenderBankCode == senderBankCode)
                .OrderByDescending(t => t.CreatedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetByBeneficiaryBankCodeAsync(string beneficiaryBankCode, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => t.BeneficiaryBankCode == beneficiaryBankCode)
                .OrderByDescending(t => t.CreatedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetByCorridorCodeAsync(string corridorCode, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => t.CorridorCode == corridorCode)
                .OrderByDescending(t => t.CreatedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileTransactionEntity>> GetSlaBreachedAsync(CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Where(t => t.SlaBreached)
                .OrderByDescending(t => t.SlaBreachedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<ReconcileTransactionEntity> CreateAsync(ReconcileTransactionEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            entity.StateEnteredAt = DateTime.UtcNow;
            entity.Uetr = entity.Uetr.ToLowerInvariant();

            _context.Transactions.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Created reconcile transaction {TransactionId} with UETR {Uetr}", entity.Id, entity.Uetr);
            return entity;
        }

        public async Task<ReconcileTransactionEntity> UpdateAsync(ReconcileTransactionEntity entity, CancellationToken cancellationToken = default)
        {
            entity.UpdatedAt = DateTime.UtcNow;

            _context.Transactions.Update(entity);
            await _context.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Updated reconcile transaction {TransactionId}", entity.Id);
            return entity;
        }

        public async Task<bool> UpdateStateAsync(long id, string newState, string? previousState, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Transactions.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null)
            {
                return false;
            }

            entity.PreviousState = previousState ?? entity.State;
            entity.StateExitedAt = DateTime.UtcNow;
            entity.State = newState;
            entity.StateEnteredAt = DateTime.UtcNow;
            entity.TransitionCount++;
            entity.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Updated state for transaction {TransactionId} from {PreviousState} to {NewState}", 
                id, entity.PreviousState, newState);
            return true;
        }

        public async Task<bool> UpdateNextPollTimeAsync(long id, DateTime nextPollAt, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Transactions.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null)
            {
                return false;
            }

            entity.NextPollAt = nextPollAt;
            entity.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> IncrementPollCountAsync(long id, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Transactions.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null)
            {
                return false;
            }

            entity.PollCount++;
            entity.LastPollAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> SetSlaBreachedAsync(long id, string breachType, DateTime breachedAt, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Transactions.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null)
            {
                return false;
            }

            entity.SlaBreached = true;
            entity.SlaBreachType = breachType;
            entity.SlaBreachedAt = breachedAt;
            entity.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync(cancellationToken);

            _logger.LogWarning("SLA breached for transaction {TransactionId}: {BreachType}", id, breachType);
            return true;
        }

        public async Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions.AnyAsync(t => t.Id == id, cancellationToken);
        }

        public async Task<bool> ExistsByUetrAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var normalizedUetr = uetr.ToLowerInvariant();
            return await _context.Transactions.AnyAsync(t => t.Uetr == normalizedUetr, cancellationToken);
        }

        public async Task<bool> ExistsByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions.AnyAsync(t => t.IdempotencyKey == idempotencyKey, cancellationToken);
        }

        public async Task<int> CountByStateAsync(string state, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions.CountAsync(t => t.State == state, cancellationToken);
        }

        public async Task<int> CountByStatesAsync(IEnumerable<string> states, CancellationToken cancellationToken = default)
        {
            var stateList = states.ToList();
            return await _context.Transactions.CountAsync(t => stateList.Contains(t.State), cancellationToken);
        }

        public async Task<int> CountPendingPollAsync(DateTime cutoffTime, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .CountAsync(t => t.NextPollAt != null && t.NextPollAt <= cutoffTime 
                    && !t.State.StartsWith("CLOSED_") && t.State != "SETTLED_FINAL", cancellationToken);
        }

        public async Task<int> CountSlaBreachedAsync(CancellationToken cancellationToken = default)
        {
            return await _context.Transactions.CountAsync(t => t.SlaBreached, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetWithLegsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Include(t => t.Legs)
                .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetWithEvidenceAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Include(t => t.Evidence.OrderByDescending(e => e.ObservedAt))
                .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetWithIncidentsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Include(t => t.Incidents.OrderByDescending(i => i.CreatedAt))
                .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);
        }

        public async Task<ReconcileTransactionEntity?> GetFullAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Transactions
                .AsNoTracking()
                .Include(t => t.Legs)
                .Include(t => t.Evidence.OrderByDescending(e => e.ObservedAt))
                .Include(t => t.PollRuns.OrderByDescending(p => p.StartedAt).Take(10))
                .Include(t => t.Incidents.OrderByDescending(i => i.CreatedAt))
                .FirstOrDefaultAsync(t => t.Id == id, cancellationToken);
        }
    }
}
