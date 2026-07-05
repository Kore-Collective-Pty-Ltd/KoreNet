using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace MLG.AnomalyHunt.Module.Data;

public class DesignTimeMLGAnomalyHuntDbContextFactory : IDesignTimeDbContextFactory<MLGAnomalyHuntDbContext>
{
    public MLGAnomalyHuntDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<MLGAnomalyHuntDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("MLG_ANOMALY_HUNT_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set POSTGRES_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseNpgsql(connectionString);
        return new MLGAnomalyHuntDbContext(optionsBuilder.Options);
    }
}
