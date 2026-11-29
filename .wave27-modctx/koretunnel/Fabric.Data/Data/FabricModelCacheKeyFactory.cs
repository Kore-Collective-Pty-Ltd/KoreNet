using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;

namespace Fabric.Data.Data
{
    /// <summary>
    /// FabricDbContext applies provider-dependent model configuration (e.g.
    /// PostgreSQL text[] arrays vs SQL Server JSON columns). The default model
    /// cache keys only on context type, which would leak one provider's model
    /// into the other when both are used in one process.
    /// </summary>
    public class FabricModelCacheKeyFactory : IModelCacheKeyFactory
    {
        public object Create(DbContext context, bool designTime)
            => (context.GetType(), context.Database.ProviderName, designTime);
    }
}
