using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreCardOrchestrator.Module.Data;

public class DesignTimeCardOrchestratorDbContextFactory : IDesignTimeDbContextFactory<CardOrchestratorDbContext>
{
    public CardOrchestratorDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<CardOrchestratorDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("CARD_ORCHESTRATOR_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_card_orchestrator;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString);
        return new CardOrchestratorDbContext(optionsBuilder.Options);
    }
}
