using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Ledger.Core.Data;

/// <summary>
/// Design-time factory — API surface preserved; provider rewired from
/// PostgreSQL to SQL Server (shared Fabric store). Connection string comes from
/// env only; the offline fallback carries no credentials (design-time model
/// building / migrations scaffolding never opens a connection).
/// </summary>
public class LedgerDbContextFactory : IDesignTimeDbContextFactory<LedgerDbContext>
{
    public LedgerDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("LEDGER_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
            ?? "Server=localhost;Database=fabric_design;Integrated Security=True;Encrypt=False;TrustServerCertificate=True";
        optionsBuilder.UseSqlServer(connectionString);

        return new LedgerDbContext(optionsBuilder.Options);
    }
}
