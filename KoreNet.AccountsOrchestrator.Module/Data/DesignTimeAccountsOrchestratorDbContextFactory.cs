using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.AccountsOrchestrator.Module.Data;

public class DesignTimeAccountsOrchestratorDbContextFactory : IDesignTimeDbContextFactory<AccountsOrchestratorDbContext>
{
    public AccountsOrchestratorDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<AccountsOrchestratorDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("ACCOUNTS_ORCHESTRATOR_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        return new AccountsOrchestratorDbContext(optionsBuilder.Options);
    }
}
