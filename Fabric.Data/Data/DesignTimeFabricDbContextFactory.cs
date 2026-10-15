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
            var sqlCs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                        ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
                        ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                        ?? throw new InvalidOperationException(
                            "PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING or FABRIC_SQL_CONNECTION_STRING for EF migrations.");
            var opts = new DbContextOptionsBuilder<FabricDbContext>();
            opts.UseSqlServer(sqlCs);
            opts.ReplaceService<Microsoft.EntityFrameworkCore.Infrastructure.IModelCacheKeyFactory, FabricModelCacheKeyFactory>();
            return new FabricDbContext(opts.Options);
        }
    }
}
