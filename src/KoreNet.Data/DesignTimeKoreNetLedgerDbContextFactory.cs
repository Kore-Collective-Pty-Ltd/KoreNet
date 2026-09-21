using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Data;

public class DesignTimeKoreNetLedgerDbContextFactory : IDesignTimeDbContextFactory<KoreNetLedgerDbContext>
{
    public KoreNetLedgerDbContext CreateDbContext(string[] args)
    {
        var connectionString = Environment.GetEnvironmentVariable("KORENET_LEDGER_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException("Set KORENET_LEDGER_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
        var optionsBuilder = new DbContextOptionsBuilder<KoreNetLedgerDbContext>()
            .UseNpgsql(connectionString, options => options.MigrationsHistoryTable("__EFMigrationsHistory", "ledger"));
        return new KoreNetLedgerDbContext(optionsBuilder.Options);
    }
}
