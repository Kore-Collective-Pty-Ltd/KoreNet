using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.Sovereign.Core.Data;

public class DesignTimeSovereignDbContextFactory : IDesignTimeDbContextFactory<SovereignDbContext>
{
    public SovereignDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SovereignDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("SOVEREIGN_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set POSTGRES_CONNECTION_STRING, KORENET_SQL_CONNECTION_STRING or KORENET_SQL_SERVER_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        return new SovereignDbContext(optionsBuilder.Options);
    }
}
