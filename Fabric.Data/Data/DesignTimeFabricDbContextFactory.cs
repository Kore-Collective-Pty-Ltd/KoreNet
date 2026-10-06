using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Fabric.Data.Data
{
    public class DesignTimeFabricDbContextFactory : IDesignTimeDbContextFactory<FabricDbContext>
    {
        public FabricDbContext CreateDbContext(string[] args)
        {
            var provider = Environment.GetEnvironmentVariable("FABRIC_DB_PROVIDER") ?? "postgres";
            var opts = new DbContextOptionsBuilder<FabricDbContext>();
            if (DependencyInjection.IsSqlServer(provider))
            {
                var sqlCs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                            ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
                            ?? throw new InvalidOperationException(
                                "Set KORENET_SQL_CONNECTION_STRING for SQL Server design-time operations.");
                opts.UseSqlServer(sqlCs);
                opts.ReplaceService<Microsoft.EntityFrameworkCore.Infrastructure.IModelCacheKeyFactory, FabricModelCacheKeyFactory>();
            }
            else
            {
                var cs = Environment.GetEnvironmentVariable("KORENET_POSTGRESQL_CONNECTION")
                         ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_POSTGRESQL_CONNECTION or KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
                opts.UseKoreDb(cs);
                opts.ReplaceService<Microsoft.EntityFrameworkCore.Infrastructure.IModelCacheKeyFactory, FabricModelCacheKeyFactory>();
            }
            return new FabricDbContext(opts.Options);
        }
    }
}
