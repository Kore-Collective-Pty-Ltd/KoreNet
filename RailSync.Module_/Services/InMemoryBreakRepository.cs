using System.Collections.Concurrent;
using RailSync.Module.Entities;
using RailSync.Module.Reconciliation;

namespace RailSync.Module.Services
{
    /// <summary>
    /// Thread-safe in-memory IBreakRepository.
    ///
    /// The railsync.reconciliation_break table exists in schema but no
    /// durable repository was ever implemented (AddRailSyncRepositories is a
    /// stub), which left every breaks endpoint failing closed with
    /// IBreakWorkflowService/IBreakRepository resolution errors. This
    /// implementation restores the breaks API; break records are operational
    /// and survive for the process lifetime. Durable persistence should
    /// replace this with an EF Core repository once the railsync schema is
    /// provisioned in the Fabric database.
    /// </summary>
    public class InMemoryBreakRepository : IBreakRepository
    {
        private readonly ConcurrentDictionary<Guid, ReconciliationBreakEntity> _breaks = new();
        private readonly object _gate = new();

        public Task<ReconciliationBreakEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default)
        {
            _breaks.TryGetValue(id, out var entity);
            return Task.FromResult(entity);
        }

        public Task<ReconciliationBreakEntity?> GetOpenBreakAsync(Guid paymentId, string breakType, CancellationToken cancellationToken = default)
        {
            var match = _breaks.Values.FirstOrDefault(b =>
                b.PaymentId == paymentId &&
                b.BreakType == breakType &&
                !BreakStatus.IsTerminal(b.Status));
            return Task.FromResult(match);
        }

        public Task<List<ReconciliationBreakEntity>> GetOpenBreaksAsync(BreakQueryOptions options, CancellationToken cancellationToken = default)
        {
            IEnumerable<ReconciliationBreakEntity> query = _breaks.Values
                .Where(b => !BreakStatus.IsTerminal(b.Status));

            if (!string.IsNullOrWhiteSpace(options.Status))
                query = query.Where(b => b.Status == options.Status);
            if (!string.IsNullOrWhiteSpace(options.Severity))
                query = query.Where(b => b.Severity == options.Severity);
            if (!string.IsNullOrWhiteSpace(options.OwnerQueue))
                query = query.Where(b => b.OwnerQueue == options.OwnerQueue);
            if (options.OpenedAfter.HasValue)
                query = query.Where(b => b.OpenedAt >= options.OpenedAfter.Value);
            if (options.SlaDeadlineBefore.HasValue)
                query = query.Where(b => b.SlaDeadline <= options.SlaDeadlineBefore.Value);

            var page = query.OrderByDescending(b => b.OpenedAt)
                .Skip(Math.Max(0, options.Offset))
                .Take(options.Limit > 0 ? options.Limit : 100)
                .ToList();
            return Task.FromResult(page);
        }

        public Task AddAsync(ReconciliationBreakEntity entity, CancellationToken cancellationToken = default)
        {
            lock (_gate)
            {
                if (entity.Id == Guid.Empty)
                    entity.Id = Guid.NewGuid();
                entity.CreatedAt = entity.CreatedAt == default ? DateTime.UtcNow : entity.CreatedAt;
                _breaks[entity.Id] = entity;
            }
            return Task.CompletedTask;
        }

        public Task UpdateAsync(ReconciliationBreakEntity entity, CancellationToken cancellationToken = default)
        {
            lock (_gate)
            {
                entity.UpdatedAt = DateTime.UtcNow;
                _breaks[entity.Id] = entity;
            }
            return Task.CompletedTask;
        }
    }
}
