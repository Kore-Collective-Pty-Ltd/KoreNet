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
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set SENTINEL_INBOUND_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
            var opts = new DbContextOptionsBuilder<SentinelInboundDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new SentinelInboundDbContext(opts);
        }
    }
}
