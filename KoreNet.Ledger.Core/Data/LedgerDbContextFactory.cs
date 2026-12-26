using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Ledger.Core.Data;

/// <summary>
/// Design-time factory — API surface preserved; provider rewired from
/// Npgsql/PostgreSQL to SQL Server (shared Fabric store).
/// </summary>
public class LedgerDbContextFactory : IDesignTimeDbContextFactory<LedgerDbContext>
{
    public LedgerDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("LEDGER_DB_CONNECTION")
            ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
            ?? "Server=localhost;Database=fabric_design;User Id=sa;Password=<redacted:rotate>;Encrypt=False;TrustServerCertificate=True";
        optionsBuilder.UseSqlServer(connectionString);

        return new LedgerDbContext(optionsBuilder.Options);
    }
}
