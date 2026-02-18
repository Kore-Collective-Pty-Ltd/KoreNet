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
                cs = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "Host=" + (Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com") + ";Database=" + (Environment.GetEnvironmentVariable("POSTGRES_DB") ?? "korenet_fabric") + ";Username=" + (Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin") + ";Password=" + (Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "") + ";Ssl Mode=Require";
            var opts = new DbContextOptionsBuilder<SentinelDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new SentinelDbContext(opts);
        }
    }
}
