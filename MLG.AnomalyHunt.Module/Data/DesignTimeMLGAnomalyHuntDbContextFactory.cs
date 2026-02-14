using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace MLG.AnomalyHunt.Module.Data;

public class DesignTimeMLGAnomalyHuntDbContextFactory : IDesignTimeDbContextFactory<MLGAnomalyHuntDbContext>
{
    public MLGAnomalyHuntDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<MLGAnomalyHuntDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("MLG_ANOMALY_HUNT_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_mlg_anomaly;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString);
        return new MLGAnomalyHuntDbContext(optionsBuilder.Options);
    }
}
