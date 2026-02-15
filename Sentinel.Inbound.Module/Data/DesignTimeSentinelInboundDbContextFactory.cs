using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Inbound.Module.Data
{
    public class DesignTimeSentinelInboundDbContextFactory : IDesignTimeDbContextFactory<SentinelInboundDbContext>
    {
        public SentinelInboundDbContext CreateDbContext(string[] args)
        {
            var cs = Environment.GetEnvironmentVariable("SENTINEL_INBOUND_DB_CONNECTION")
                     ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=sentinel_inbound;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
            var opts = new DbContextOptionsBuilder<SentinelInboundDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new SentinelInboundDbContext(opts);
        }
    }
}
