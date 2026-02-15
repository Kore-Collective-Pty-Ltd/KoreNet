using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Ledger.Core.Data;

public class LedgerDbContextFactory : IDesignTimeDbContextFactory<LedgerDbContext>
{
    public LedgerDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<LedgerDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("LEDGER_DB_CONNECTION")
            ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_ledger;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        optionsBuilder.UseNpgsql(connectionString);
        
        return new LedgerDbContext(optionsBuilder.Options);
    }
}
