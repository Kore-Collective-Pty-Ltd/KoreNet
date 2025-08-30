using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ULL;

namespace Fabric.Data.Repositories
{
    public interface IULLRepositoryImpl : IULLRepository
    {
    }

    public class ULLRepository : IULLRepositoryImpl
    {
        private readonly Data.FabricDbContext _db;

        public ULLRepository(Data.FabricDbContext db)
        {
            _db = db;
        }

        public async Task StoreSnapshotAsync(DateTimeOffset ts, decimal ullValue, decimal aggregated, CancellationToken ct = default)
        {
            var e = new Entities.ULLSnapshotEntity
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
