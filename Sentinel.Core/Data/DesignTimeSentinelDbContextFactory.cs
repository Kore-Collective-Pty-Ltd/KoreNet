using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Core.Data;

public class DesignTimeSentinelDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
{
    public SentinelDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_CORE_DB_CONNECTION")
            ?? throw new InvalidOperationException("Postgres connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed).");
        optionsBuilder.UseNpgsql(connectionString);
        return new SentinelDbContext(optionsBuilder.Options);
    }
}
