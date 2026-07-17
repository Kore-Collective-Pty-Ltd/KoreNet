using System;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;

namespace Fabric.Data.Repositories
{
    public interface IStagedTransactionRepository
    {
        Task<StagedTransactionEntity> PrepareAsync(StagedTransactionEntity entity, CancellationToken ct = default);
        Task<StagedTransactionEntity?> GetAsync(Guid id, CancellationToken ct = default);
        Task<bool> CommitAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default);
        Task<bool> AbortAsync(Guid id, byte[]? expectedRowVersion, CancellationToken ct = default);
    }
}
