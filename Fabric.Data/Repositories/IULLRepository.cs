using System;
using System.Threading;
using System.Threading.Tasks;

namespace Fabric.Data.Repositories
{
    public interface IULLRepository
    {
        Task AddSnapshotAsync(DateTimeOffset ts, decimal ullValue, decimal aggregated, CancellationToken ct = default);
    }
}
