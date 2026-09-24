using System;
using System.Collections;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Repositories
{
    public class StagedTransactionRepository : IStagedTransactionRepository
    {
        private readonly FabricDbContext _db;

        public StagedTransactionRepository(FabricDbContext db)
        {
            _db = db;
        }

        public async Task<StagedTransactionEntity> PrepareAsync(StagedTransactionEntity entity, CancellationToken ct = default)
        {
            entity.Id = entity.Id == Guid.Empty ? Guid.Empty : entity.Id;
            entity.State = StagedTransactionState.Prepared;
            entity.PreparedAt = DateTimeOffset.UtcNow;
            await _db.StagedTransactions.AddAsync(entity, ct);
            await _db.SaveChangesAsync(ct);
            return entity;
        }

        public Task<StagedTransactionEntity?> GetAsync(Guid id, CancellationToken ct = default)
        {
            return _db.StagedTransactions.AsNoTracking().FirstOrDefaultAsync(x => x.Id == id, ct);
        }

        public async Task<bool> CommitAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default)
        {
            var e = await _db.StagedTransactions.FirstOrDefaultAsync(x => x.Id == id, ct);
            if (e == null) return false;
            if (e.State != StagedTransactionState.Prepared) return false;
            if (expectedRowVersion != null && e.RowVersion != null && !StructuralComparisons.StructuralEqualityComparer.Equals(e.RowVersion, expectedRowVersion)) return false;
            e.State = StagedTransactionState.Committed;
            await _db.SaveChangesAsync(ct);
            return true;
        }

        public async Task<bool> AbortAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default)
        {
            var e = await _db.StagedTransactions.FirstOrDefaultAsync(x => x.Id == id, ct);
            if (e == null) return false;
            if (e.State != StagedTransactionState.Prepared) return false;
            if (expectedRowVersion != null && e.RowVersion != null && !StructuralComparisons.StructuralEqualityComparer.Equals(e.RowVersion, expectedRowVersion)) return false;
            e.State = StagedTransactionState.Aborted;
            await _db.SaveChangesAsync(ct);
            return true;
        }
    }
}
