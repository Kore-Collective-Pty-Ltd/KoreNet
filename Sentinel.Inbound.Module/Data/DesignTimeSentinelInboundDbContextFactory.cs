using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Sentinel.Inbound.Module.Data;

public class DesignTimeSentinelInboundDbContextFactory : IDesignTimeDbContextFactory<SentinelInboundDbContext>
{
    public SentinelInboundDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelInboundDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_INBOUND_DB_CONNECTION");
        optionsBuilder.UseKoreDb(connectionString);
        return new SentinelInboundDbContext(optionsBuilder.Options);
    }
}
