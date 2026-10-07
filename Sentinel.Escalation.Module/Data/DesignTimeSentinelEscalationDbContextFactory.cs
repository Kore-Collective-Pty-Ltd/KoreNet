using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Sentinel.Escalation.Module.Data
{
    public class DesignTimeSentinelEscalationDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
    {
        public SentinelDbContext CreateDbContext(string[] args)
        {
            var cs = Environment.GetEnvironmentVariable("SENTINEL_ESCALATION_DB_CONNECTION")
                     ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("ConnectionStrings__SentinelDb");

            if (string.IsNullOrWhiteSpace(cs))
                cs = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
            var opts = new DbContextOptionsBuilder<SentinelDbContext>()
                .UseKoreDb(cs)
                .Options;
            return new SentinelDbContext(opts);
        }
    }
}
