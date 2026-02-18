using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.LedgerFinality.Data;

public class DesignTimeLedgerFinalityDbContextFactory : IDesignTimeDbContextFactory<LedgerFinalityDbContext>
{
    public LedgerFinalityDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerFinalityDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("LEDGER_FINALITY_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "Host=" + (Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com") + ";Database=" + (Environment.GetEnvironmentVariable("POSTGRES_DB") ?? "korenet_fabric") + ";Username=" + (Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin") + ";Password=" + (Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "") + ";Ssl Mode=Require";
        optionsBuilder.UseNpgsql(connectionString, npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
        });
        return new LedgerFinalityDbContext(optionsBuilder.Options);
    }
}
