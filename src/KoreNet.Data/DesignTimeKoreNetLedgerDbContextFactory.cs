using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Data;

public class DesignTimeKoreNetLedgerDbContextFactory : IDesignTimeDbContextFactory<KoreNetLedgerDbContext>
{
    public KoreNetLedgerDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<KoreNetLedgerDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("KORENET_LEDGER_DB_CONNECTION")
            ?? "Server=tcp:koresql0001.database.windows.net,1433;Database=KoreNetLedgerDb;User ID=sqladmin;Password=S!exy123>?>45;Encrypt=true;TrustServerCertificate=true;Connection Timeout=30;MultipleActiveResultSets=true";
        optionsBuilder.UseSqlServer(connectionString);
        return new KoreNetLedgerDbContext(optionsBuilder.Options);
    }
}
