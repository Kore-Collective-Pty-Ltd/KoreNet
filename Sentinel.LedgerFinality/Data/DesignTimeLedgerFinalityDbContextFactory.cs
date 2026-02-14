using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.LedgerFinality.Data;

public class DesignTimeLedgerFinalityDbContextFactory : IDesignTimeDbContextFactory<LedgerFinalityDbContext>
{
    public LedgerFinalityDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerFinalityDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("LEDGER_FINALITY_DB_CONNECTION")
            ?? "Host=localhost;Database=korenet_ledger_finality;Username=postgres;Password=postgres";
        optionsBuilder.UseNpgsql(connectionString, npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
        });
        return new LedgerFinalityDbContext(optionsBuilder.Options);
    }
}
