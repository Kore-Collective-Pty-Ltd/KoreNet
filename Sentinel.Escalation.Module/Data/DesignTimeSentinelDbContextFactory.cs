using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Escalation.Module.Data;

public class DesignTimeSentinelDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
{
    public SentinelDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_ESCALATION_DB_CONNECTION")
            ?? "Server=tcp:koresql0001.database.windows.net,1433;Database=SentinelDb;User ID=sqladmin;Password=S!exy123>?>45;Encrypt=true;TrustServerCertificate=true;Connection Timeout=30;MultipleActiveResultSets=true";
        optionsBuilder.UseSqlServer(connectionString);
        return new SentinelDbContext(optionsBuilder.Options);
    }
}
