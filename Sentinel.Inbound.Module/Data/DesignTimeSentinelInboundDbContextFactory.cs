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
                     ?? $"Server={Environment.GetEnvironmentVariable("SQL_SERVER_HOST") ?? "koresql0001.database.windows.net"};Database=sentinel_inbound;User Id={Environment.GetEnvironmentVariable("SQL_SERVER_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("SQL_SERVER_PASSWORD") ?? "S!exy!@#12345"};TrustServerCertificate=True;Encrypt=True";
            var opts = new DbContextOptionsBuilder<SentinelInboundDbContext>()
                .UseSqlServer(cs)
                .Options;
            return new SentinelInboundDbContext(opts);
        }
    }
}
