using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.PreGenesisReadiness.Infrastructure.Persistence;

/// <summary>
/// Design-time factory for EF Core migrations.
/// Uses Azure PostgreSQL as per KoreNet requirements.
/// </summary>
public sealed class DesignTimeReadinessDbContextFactory : IDesignTimeDbContextFactory<ReadinessDbContext>
{
    public ReadinessDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<ReadinessDbContext>();

        var connectionString = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? "Host=localhost;Database=korenet_readiness;Username=postgres;SSL Mode=Prefer";

        optionsBuilder.UseNpgsql(connectionString, o =>
        {
            o.MigrationsHistoryTable("__ef_migrations_history", "readiness_core");
        });

        return new ReadinessDbContext(optionsBuilder.Options);
    }
}
