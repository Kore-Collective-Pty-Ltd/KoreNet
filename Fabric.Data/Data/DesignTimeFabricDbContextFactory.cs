using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Fabric.Data.Data
{
    public class DesignTimeFabricDbContextFactory : IDesignTimeDbContextFactory<FabricDbContext>
    {
        public FabricDbContext CreateDbContext(string[] args)
        {
            // Always use Azure PostgreSQL
            var cs = Environment.GetEnvironmentVariable("KORENET_POSTGRESQL_CONNECTION")
                     ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                     ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_POSTGRESQL_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
            var opts = new DbContextOptionsBuilder<FabricDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new FabricDbContext(opts);
        }
    }
}
