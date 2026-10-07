using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Watchdog.Module.Data;

public class DesignTimeWatchdogDbContextFactory : IDesignTimeDbContextFactory<WatchdogDbContext>
{
    public WatchdogDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<WatchdogDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("WATCHDOG_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        return new WatchdogDbContext(optionsBuilder.Options);
    }
}
