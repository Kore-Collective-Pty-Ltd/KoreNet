using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace MLG.AnomalyHunt.Module.Data;

public class DesignTimeMLGAnomalyHuntDbContextFactory : IDesignTimeDbContextFactory<MLGAnomalyHuntDbContext>
{
    public MLGAnomalyHuntDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<MLGAnomalyHuntDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("MLG_ANOMALY_HUNT_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "Host=" + (Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com") + ";Database=" + (Environment.GetEnvironmentVariable("POSTGRES_DB") ?? "korenet_fabric") + ";Username=" + (Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin") + ";Password=" + (Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "") + ";Ssl Mode=Require";
        optionsBuilder.UseNpgsql(connectionString);
        return new MLGAnomalyHuntDbContext(optionsBuilder.Options);
    }
}
