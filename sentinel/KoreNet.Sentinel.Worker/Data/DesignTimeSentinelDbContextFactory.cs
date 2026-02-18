using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Sentinel.Worker.Data;

public class DesignTimeSentinelDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
{
    public SentinelDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SENTINEL_WORKER_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "Host=" + (Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com") + ";Database=" + (Environment.GetEnvironmentVariable("POSTGRES_DB") ?? "korenet_fabric") + ";Username=" + (Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin") + ";Password=" + (Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "") + ";Ssl Mode=Require";
        optionsBuilder.UseNpgsql(connectionString);
        return new SentinelDbContext(optionsBuilder.Options);
    }
}
