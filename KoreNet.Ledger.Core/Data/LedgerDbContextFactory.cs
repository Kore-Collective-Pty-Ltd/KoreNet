using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.Ledger.Core.Data;

public class LedgerDbContextFactory : IDesignTimeDbContextFactory<LedgerDbContext>
{
    public LedgerDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("LEDGER_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? throw new InvalidOperationException("Set LEDGER_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING for EF migrations.");
        optionsBuilder.UseKoreDb(connectionString);
        
        return new LedgerDbContext(optionsBuilder.Options);
    }
}
