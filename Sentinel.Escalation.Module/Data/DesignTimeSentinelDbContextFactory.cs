using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Escalation.Module.Data;

public class DesignTimeSentinelDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
{
    public SentinelDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_ESCALATION_DB_CONNECTION")
            ?? "Host=korenetprog.postgres.database.azure.com;Database=korenet_sentinel;Username=bryanadmin;Password=REPLACE_ME;SSL Mode=Require;Trust Server Certificate=true";
        optionsBuilder.UseNpgsql(connectionString);
        return new SentinelDbContext(optionsBuilder.Options);
    }
}
