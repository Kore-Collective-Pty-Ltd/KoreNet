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
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set CARD_ORCHESTRATOR_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseNpgsql(connectionString);
        return new CardOrchestratorDbContext(optionsBuilder.Options);
    }
}
