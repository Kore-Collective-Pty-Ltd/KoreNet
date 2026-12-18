using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Persistence;

/// <summary>
/// Design-time factory for EF Core migrations.
/// Uses Azure Azure SQL as per KoreNet requirements.
/// </summary>
public sealed class DesignTimeReadinessDbContextFactory : IDesignTimeDbContextFactory<ReadinessDbContext>
{
    public ReadinessDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<ReadinessDbContext>();

        var connectionString = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING");

        optionsBuilder.UseKoreDb(connectionString, sqlserver: o =>
        {
            o.MigrationsHistoryTable("__EFMigrationsHistory", "readiness_core");
        });

        return new ReadinessDbContext(optionsBuilder.Options);
    }
}
