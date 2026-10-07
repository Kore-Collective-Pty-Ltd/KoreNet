using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.Data;

public class DesignTimeKoreNetLedgerDbContextFactory : IDesignTimeDbContextFactory<KoreNetLedgerDbContext>
{
    public KoreNetLedgerDbContext CreateDbContext(string[] args)
    {
        var connectionString = Environment.GetEnvironmentVariable("KORENET_LEDGER_DB_CONNECTION")
            ?? KoreDb.ResolveConnectionString(null, "FabricSqlDb")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException("Set KORENET_LEDGER_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
        var optionsBuilder = new DbContextOptionsBuilder<KoreNetLedgerDbContext>()
            .UseKoreDb(connectionString, npgsql: options => options.MigrationsHistoryTable("__EFMigrationsHistory", "ledger"), sqlserver: options => options.MigrationsHistoryTable("__EFMigrationsHistory", "ledger"));
        return new KoreNetLedgerDbContext(optionsBuilder.Options);
    }
}
