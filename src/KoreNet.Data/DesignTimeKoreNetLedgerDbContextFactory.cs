using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Data;

public class DesignTimeKoreNetLedgerDbContextFactory : IDesignTimeDbContextFactory<KoreNetLedgerDbContext>
{
    public KoreNetLedgerDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<KoreNetLedgerDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("KORENET_LEDGER_DB_CONNECTION")
            ?? "Host=korenetprog.postgres.database.azure.com;Database=korenet_ledger;Username=bryanadmin;Password=REPLACE_ME;SSL Mode=Require;Trust Server Certificate=true";
        optionsBuilder.UseNpgsql(connectionString);
        return new KoreNetLedgerDbContext(optionsBuilder.Options);
    }
}
