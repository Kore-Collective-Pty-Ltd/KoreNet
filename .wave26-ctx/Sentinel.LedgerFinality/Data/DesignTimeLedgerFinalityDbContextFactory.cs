using KoreNet.Common.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.LedgerFinality.Data;

public class DesignTimeLedgerFinalityDbContextFactory : IDesignTimeDbContextFactory<LedgerFinalityDbContext>
{
    public LedgerFinalityDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerFinalityDbContext>();
        // Mirror the runtime registration: SQL Server via KoreDb so scaffolded
        // migrations carry T-SQL column types and the legacy type map applies.
        // Set KORENET_SQL_CONNECTION_STRING to any syntactically valid string;
        // design-time scaffolding never opens the connection.
        optionsBuilder.UseKoreDb(null, null, "LedgerFinalityDb",
            sqlserver => sqlserver.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality"));
        return new LedgerFinalityDbContext(optionsBuilder.Options);
    }
}
