using System;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;
using Fabric.Data.Data;

namespace Fabric.Data.Repositories
{
    public class ULLRepository : IULLRepository
    {
        private readonly FabricDbContext _db;

        public ULLRepository(FabricDbContext db)
        {
            _db = db;
        }

        public async Task AddSnapshotAsync(DateTimeOffset ts, decimal ullValue, decimal aggregated, CancellationToken ct = default)
        {
            var e = new ULLSnapshotEntity
            {
                Id = Guid.NewGuid(),
                Timestamp = ts,
                UllValue = ullValue,
                Aggregated = aggregated
            };
            await _db.ULLSnapshots.AddAsync(e, ct);
            await _db.SaveChangesAsync(ct);
        }
    }
}
