using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Sentinel.Core.Data;

public class DesignTimeSentinelDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
{
    public SentinelDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_CORE_DB_CONNECTION")
            ?? "Host=korenetprog.postgres.database.azure.com;Database=korenet_sentinel;Username=bryanadmin;Password=REPLACE_ME;SSL Mode=Require;Trust Server Certificate=true";
        optionsBuilder.UseKoreDb(connectionString);
        return new SentinelDbContext(optionsBuilder.Options);
    }
}
