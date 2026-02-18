using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Watchdog.Module.Data;

public class DesignTimeWatchdogDbContextFactory : IDesignTimeDbContextFactory<WatchdogDbContext>
{
    public WatchdogDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<WatchdogDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("WATCHDOG_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "Host=" + (Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com") + ";Database=" + (Environment.GetEnvironmentVariable("POSTGRES_DB") ?? "korenet_fabric") + ";Username=" + (Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin") + ";Password=" + (Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "") + ";Ssl Mode=Require";
        optionsBuilder.UseNpgsql(connectionString);
        return new WatchdogDbContext(optionsBuilder.Options);
    }
}
