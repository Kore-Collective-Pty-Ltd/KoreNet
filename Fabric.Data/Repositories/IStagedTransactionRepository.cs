using System;
using System.Threading;
using System.Threading.Tasks;
using System.Collections;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Repositories
{
    public interface IStagedTransactionRepository
    {
        Task<StagedTransactionEntity> PrepareAsync(StagedTransactionEntity entity, CancellationToken ct = default);
        Task<StagedTransactionEntity?> GetAsync(Guid id, CancellationToken ct = default);
        Task<bool> CommitAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default);
        Task<bool> AbortAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default);
    }

    public class StagedTransactionRepository : IStagedTransactionRepository
    {
        private readonly Data.FabricDbContext _db;

        public StagedTransactionRepository(Data.FabricDbContext db)
        {
            _db = db;
        }

        public async Task<StagedTransactionEntity> PrepareAsync(StagedTransactionEntity entity, CancellationToken ct = default)
        {
            entity.State = StagedTransactionState.Prepared;
            entity.PreparedAt = DateTimeOffset.UtcNow;
            _db.StagedTransactions.Add(entity);
            await _db.SaveChangesAsync(ct);
            return entity;
        }

        public Task<StagedTransactionEntity?> GetAsync(Guid id, CancellationToken ct = default)
        {
            return _db.StagedTransactions.AsNoTracking().FirstOrDefaultAsync(x => x.Id == id, ct);
        }

        public async Task<bool> CommitAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default)
        {
            var entity = await _db.StagedTransactions.FirstOrDefaultAsync(x => x.Id == id, ct);
            if (entity == null) return false;
            if (entity.State != StagedTransactionState.Prepared) return false;
            if (expectedRowVersion != null && entity.RowVersion != null && !StructuralComparisons.StructuralEqualityComparer.Equals(entity.RowVersion, expectedRowVersion)) return false;
            entity.State = StagedTransactionState.Committed;
            await _db.SaveChangesAsync(ct);
            return true;
        }

        public async Task<bool> AbortAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default)
        {
            var entity = await _db.StagedTransactions.FirstOrDefaultAsync(x => x.Id == id, ct);
            if (entity == null) return false;
            if (entity.State != StagedTransactionState.Prepared) return false;
            if (expectedRowVersion != null && entity.RowVersion != null && !StructuralComparisons.StructuralEqualityComparer.Equals(entity.RowVersion, expectedRowVersion)) return false;
            entity.State = StagedTransactionState.Aborted;
            await _db.SaveChangesAsync(ct);
            return true;
        }
    }
}
