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
                throw new InvalidOperationException("[DB-CONNECTION] Set SENTINEL_INBOUND_DB_CONNECTION (PostgreSQL)");

            var opts = new DbContextOptionsBuilder<SentinelInboundDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new SentinelInboundDbContext(opts);
        }
    }
}
