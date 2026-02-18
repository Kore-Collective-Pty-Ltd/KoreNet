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
                     ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("ConnectionStrings__SentinelDb");

            if (string.IsNullOrWhiteSpace(cs))
                cs = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD")};SSL Mode=Require;Trust Server Certificate=true";
            var opts = new DbContextOptionsBuilder<SentinelInboundDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new SentinelInboundDbContext(opts);
        }
    }
}
