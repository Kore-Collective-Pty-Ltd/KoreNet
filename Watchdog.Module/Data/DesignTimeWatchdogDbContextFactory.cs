using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Watchdog.Module.Data;

public class DesignTimeWatchdogDbContextFactory : IDesignTimeDbContextFactory<WatchdogDbContext>
{
    public WatchdogDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<WatchdogDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("WATCHDOG_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_watchdog;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString);
        return new WatchdogDbContext(optionsBuilder.Options);
    }
}
