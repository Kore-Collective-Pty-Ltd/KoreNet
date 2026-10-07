using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace Sentinel.LedgerFinality.Data;

public class DesignTimeLedgerFinalityDbContextFactory : IDesignTimeDbContextFactory<LedgerFinalityDbContext>
{
    public LedgerFinalityDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerFinalityDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("LEDGER_FINALITY_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_finality");
        });
        return new LedgerFinalityDbContext(optionsBuilder.Options);
    }
}
