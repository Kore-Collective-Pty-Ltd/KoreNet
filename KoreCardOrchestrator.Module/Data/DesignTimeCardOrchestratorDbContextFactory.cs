using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreCardOrchestrator.Module.Data;

public class DesignTimeCardOrchestratorDbContextFactory : IDesignTimeDbContextFactory<CardOrchestratorDbContext>
{
    public CardOrchestratorDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<CardOrchestratorDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("CARD_ORCHESTRATOR_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set CARD_ORCHESTRATOR_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        return new CardOrchestratorDbContext(optionsBuilder.Options);
    }
}
