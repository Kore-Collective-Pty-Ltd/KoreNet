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
                     ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_fabric;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
            var opts = new DbContextOptionsBuilder<FabricDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new FabricDbContext(opts);
        }
    }
}
