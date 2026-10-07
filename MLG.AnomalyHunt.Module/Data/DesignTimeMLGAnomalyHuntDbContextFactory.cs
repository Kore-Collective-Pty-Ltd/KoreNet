using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace MLG.AnomalyHunt.Module.Data;

public class DesignTimeMLGAnomalyHuntDbContextFactory : IDesignTimeDbContextFactory<MLGAnomalyHuntDbContext>
{
    public MLGAnomalyHuntDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<MLGAnomalyHuntDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("MLG_ANOMALY_HUNT_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        return new MLGAnomalyHuntDbContext(optionsBuilder.Options);
    }
}
