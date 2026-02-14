using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Sentinel.Worker.Data;

public class DesignTimeSentinelDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
{
    public SentinelDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_WORKER_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_sentinel_worker;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString);
        return new SentinelDbContext(optionsBuilder.Options);
    }
}
