using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using Microsoft.EntityFrameworkCore.Diagnostics;

namespace KoreNet.Data;

public class DesignTimeKoreNetLedgerDbContextFactory : IDesignTimeDbContextFactory<KoreNetLedgerDbContext>
{
    public KoreNetLedgerDbContext CreateDbContext(string[] args)
    {
        var connectionString = Environment.GetEnvironmentVariable("KORENET_LEDGER_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException("Set KORENET_LEDGER_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.");
        var optionsBuilder = new DbContextOptionsBuilder<KoreNetLedgerDbContext>()
            .UseNpgsql(connectionString)
            .ConfigureWarnings(w => w.Ignore(RelationalEventId.PendingModelChangesWarning));
        return new KoreNetLedgerDbContext(optionsBuilder.Options);
    }
}
