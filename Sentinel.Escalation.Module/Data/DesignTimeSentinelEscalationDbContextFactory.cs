using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Escalation.Module.Data
{
    public class DesignTimeSentinelEscalationDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
    {
        public SentinelDbContext CreateDbContext(string[] args)
        {
            var cs = Environment.GetEnvironmentVariable("SENTINEL_ESCALATION_DB_CONNECTION")
                     ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("ConnectionStrings__SentinelDb");

            if (string.IsNullOrWhiteSpace(cs))
                throw new InvalidOperationException("[DB-CONNECTION] Set SENTINEL_ESCALATION_DB_CONNECTION (PostgreSQL)");

            var opts = new DbContextOptionsBuilder<SentinelDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new SentinelDbContext(opts);
        }
    }
}
