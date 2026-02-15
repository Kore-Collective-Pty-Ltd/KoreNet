using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Inbound.Module.Data;

public class DesignTimeSentinelInboundDbContextFactory : IDesignTimeDbContextFactory<SentinelInboundDbContext>
{
    public SentinelInboundDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelInboundDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_INBOUND_DB_CONNECTION")
            ?? "Server=tcp:koresql0001.database.windows.net,1433;Database=SentinelDb;User ID=sqladmin;Password=S!exy123>?>45;Encrypt=true;TrustServerCertificate=true;Connection Timeout=30;MultipleActiveResultSets=true";
        optionsBuilder.UseSqlServer(connectionString);
        return new SentinelInboundDbContext(optionsBuilder.Options);
    }
}
