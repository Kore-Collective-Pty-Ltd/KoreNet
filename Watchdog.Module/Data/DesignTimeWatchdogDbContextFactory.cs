using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Watchdog.Module.Data;

public class DesignTimeWatchdogDbContextFactory : IDesignTimeDbContextFactory<WatchdogDbContext>
{
    public WatchdogDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<WatchdogDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("WATCHDOG_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set POSTGRES_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseNpgsql(connectionString);
        return new WatchdogDbContext(optionsBuilder.Options);
    }
}
