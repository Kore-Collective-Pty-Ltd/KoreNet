using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.AccountsOrchestrator.Module.Data;

public class DesignTimeAccountsOrchestratorDbContextFactory : IDesignTimeDbContextFactory<AccountsOrchestratorDbContext>
{
    public AccountsOrchestratorDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<AccountsOrchestratorDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("ACCOUNTS_ORCHESTRATOR_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_accounts_orchestrator;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString);
        return new AccountsOrchestratorDbContext(optionsBuilder.Options);
    }
}
