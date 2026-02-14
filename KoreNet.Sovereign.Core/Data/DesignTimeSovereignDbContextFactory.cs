using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Sovereign.Core.Data;

public class DesignTimeSovereignDbContextFactory : IDesignTimeDbContextFactory<SovereignDbContext>
{
    public SovereignDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SovereignDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SOVEREIGN_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_sovereign;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString);
        return new SovereignDbContext(optionsBuilder.Options);
    }
}
