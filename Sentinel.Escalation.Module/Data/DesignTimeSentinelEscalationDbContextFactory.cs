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
                     ?? $"Server={Environment.GetEnvironmentVariable("SQL_SERVER_HOST") ?? "koresql0001.database.windows.net"};Database=sentinel_escalation;User Id={Environment.GetEnvironmentVariable("SQL_SERVER_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("SQL_SERVER_PASSWORD") ?? "S!exy!@#12345"};TrustServerCertificate=True;Encrypt=True";
            var opts = new DbContextOptionsBuilder<SentinelDbContext>()
                .UseSqlServer(cs)
                .Options;
            return new SentinelDbContext(opts);
        }
    }
}
