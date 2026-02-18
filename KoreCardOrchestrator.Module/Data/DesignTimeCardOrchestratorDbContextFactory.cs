using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreCardOrchestrator.Module.Data;

public class DesignTimeCardOrchestratorDbContextFactory : IDesignTimeDbContextFactory<CardOrchestratorDbContext>
{
    public CardOrchestratorDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<CardOrchestratorDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("CARD_ORCHESTRATOR_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD")};SSL Mode=Require;Trust Server Certificate=true";
        optionsBuilder.UseNpgsql(connectionString);
        return new CardOrchestratorDbContext(optionsBuilder.Options);
    }
}
